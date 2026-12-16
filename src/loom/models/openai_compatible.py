"""OpenAI-compatible Chat Completions model using the official OpenAI SDK."""
import inspect
import json
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI

from loom.core.model import ModelEvent, ModelRequest


class OpenAICompatibleModel:
    """Chat Completions adapter backed by ``openai.AsyncOpenAI``."""

    def __init__(self, *, base_url: str, api_key: str | None, model: str,
                 transport: Any | None = None, user_agent: str = "LOOM/0.0.1",
                 client: Any | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.user_agent = user_agent
        self.transport = transport
        self.client = client
        self._emitted_calls: list[dict[str, Any]] = []

    @classmethod
    def from_env(cls) -> "OpenAICompatibleModel":
        import os
        return cls(
            base_url=os.environ.get("LOOM_MODEL_BASE_URL", "https://api.openai.com/v1"),
            api_key=os.environ.get("LOOM_MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            model=os.environ.get("LOOM_MODEL", "gpt-4o-mini"),
        )

    def _messages(self, request: ModelRequest) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        tool_index = 0
        for message in request.messages:
            if message.get("role") != "tool" or message.get("tool_call_id"):
                messages.append(message)
                continue
            if tool_index < len(self._emitted_calls):
                call = self._emitted_calls[tool_index]
                if not messages or messages[-1].get("role") not in ("assistant", "tool") \
                        or (messages[-1].get("role") == "assistant" and not messages[-1].get("tool_calls")):
                    messages.append({"role": "assistant", "content": None, "tool_calls": [call]})
                elif messages[-1].get("role") == "tool":
                    for previous in reversed(messages):
                        if previous.get("role") == "assistant" and previous.get("tool_calls"):
                            previous["tool_calls"].append(call)
                            break
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "name": call["function"]["name"], "content": str(message.get("content", ""))})
            else:
                messages.append({"role": "user", "content": "[tool result] " + str(message.get("content", ""))})
            tool_index += 1
        return messages

    async def complete(self, request: ModelRequest) -> AsyncIterator[ModelEvent]:
        if not self.api_key:
            raise ValueError("api_key is required for OpenAI-compatible model")
        tools = [{"type": "function", "function": {key: value for key in ("name", "description", "parameters") if (value := tool.get(key)) is not None}}
                 for tool in request.tools]
        kwargs: dict[str, Any] = {"model": self.model, "messages": self._messages(request)}
        if tools:
            kwargs["tools"] = tools
        if self.transport is not None:
            response = self.transport(self.base_url + "/chat/completions", kwargs, self.api_key)
            if inspect.isawaitable(response):
                response = await response
        else:
            client = self.client or AsyncOpenAI(api_key=self.api_key, base_url=self.base_url,
                                                default_headers={"User-Agent": self.user_agent})
            response = await client.chat.completions.create(**kwargs)
        if hasattr(response, "model_dump"):
            response = response.model_dump()
        usage = response.get("usage") or {}
        usage_data = {"input_tokens": usage.get("prompt_tokens", 0),
                      "output_tokens": usage.get("completion_tokens", 0), "cost": usage.get("cost", 0.0)}
        message = (response.get("choices") or [{}])[0].get("message") or {}
        first = True
        for raw_call in message.get("tool_calls") or []:
            call = raw_call if isinstance(raw_call, dict) else raw_call.model_dump()
            function = call.get("function") or {}
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            stored = {"id": call.get("id") or f"call_{len(self._emitted_calls)}", "type": "function",
                      "function": {"name": function.get("name"), "arguments": json.dumps(arguments)}}
            self._emitted_calls.append(stored)
            yield ModelEvent(kind="tool_call", tool_name=function.get("name"), tool_args=arguments,
                             **(usage_data if first else {}))
            first = False
        text = message.get("content") or ""
        if text:
            yield ModelEvent(kind="text", text=text, **(usage_data if first else {}))
