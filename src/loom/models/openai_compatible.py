"""OpenAI-compatible Chat Completions model using only the standard library."""
import inspect
import json
from collections.abc import AsyncIterator, Callable
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from loom.core.model import ModelEvent, ModelRequest


class OpenAICompatibleModel:
    """Small Chat Completions adapter; transport is injectable for unit tests."""

    def __init__(self, *, base_url: str, api_key: str | None, model: str,
                 transport: Callable[..., Any] | None = None,
                 user_agent: str = "LOOM/0.0.1"):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.user_agent = user_agent
        self.transport = transport or self._http_transport
        self._emitted_calls: list[dict[str, Any]] = []

    @classmethod
    def from_env(cls) -> "OpenAICompatibleModel":
        import os

        return cls(
            base_url=os.environ.get("LOOM_MODEL_BASE_URL", "https://api.openai.com/v1"),
            api_key=os.environ.get("LOOM_MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            model=os.environ.get("LOOM_MODEL", "gpt-4o-mini"),
        )

    async def complete(self, request: ModelRequest) -> AsyncIterator[ModelEvent]:
        if not self.api_key:
            raise ValueError("api_key is required for OpenAI-compatible model")
        # The core loop records tool outputs without provider call ids.
        # Rebuild spec-shaped history: assistant tool_calls (recorded when this
        # adapter emitted them, in order) followed by role=tool results with
        # matching tool_call_id/name. Outputs with no recorded call (e.g. a
        # resumed journal) fall back to user-role tool results.
        messages: list[dict[str, Any]] = []
        tool_index = 0
        for m in request.messages:
            if m.get("role") != "tool" or m.get("tool_call_id"):
                messages.append(m)
                continue
            if tool_index < len(self._emitted_calls):
                call = self._emitted_calls[tool_index]
                if not messages or messages[-1].get("role") not in ("assistant", "tool") \
                        or messages[-1].get("tool_calls") is None and messages[-1].get("role") == "assistant":
                    messages.append({"role": "assistant", "content": None,
                                     "tool_calls": [call]})
                elif messages[-1].get("role") == "tool":
                    # Same batch: extend the preceding assistant message.
                    for prev in reversed(messages):
                        if prev.get("role") == "assistant" and prev.get("tool_calls"):
                            if call not in prev["tool_calls"]:
                                prev["tool_calls"].append(call)
                            break
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "name": call["function"]["name"],
                                 "content": str(m.get("content", ""))})
            else:
                messages.append({"role": "user",
                                 "content": "[tool result] " + str(m.get("content", ""))})
            tool_index += 1
        payload = {"model": self.model, "messages": messages}
        if request.tools:
            payload["tools"] = [
                {"type": "function",
                 "function": {k: tool[k] for k in ("name", "description", "parameters")
                              if k in tool}}
                for tool in request.tools
            ]
        response = self.transport(self.base_url + "/chat/completions", payload, self.api_key)
        if inspect.isawaitable(response):
            response = await response
        usage = response.get("usage") or {}
        usage_data = {"input_tokens": usage.get("prompt_tokens", 0),
                      "output_tokens": usage.get("completion_tokens", 0),
                      "cost": usage.get("cost", 0.0)}
        first = True
        message = (response.get("choices") or [{}])[0].get("message") or {}
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            self._emitted_calls.append({
                "id": call.get("id") or f"call_{len(self._emitted_calls)}",
                "type": "function",
                "function": {"name": function.get("name"),
                             "arguments": function.get("arguments", "{}")
                             if isinstance(function.get("arguments"), str)
                             else json.dumps(function.get("arguments", {}))},
            })
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            event_usage = usage_data if first else {}
            first = False
            yield ModelEvent(kind="tool_call", tool_name=function.get("name"),
                             tool_args=arguments, **event_usage)
        text = message.get("content") or ""
        if text:
            yield ModelEvent(kind="text", text=text, **(usage_data if first else {}))

    def _http_transport(self, url: str, payload: dict[str, Any], api_key: str) -> dict[str, Any]:
        body = json.dumps(payload).encode()
        request = Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
            "User-Agent": self.user_agent})
        try:
            with urlopen(request) as response:  # nosec B310: caller-selected endpoint
                return json.loads(response.read())
        except HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:500]
            raise RuntimeError(f"model endpoint HTTP {exc.code}: {detail}") from exc
