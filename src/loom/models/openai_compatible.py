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
        # The core loop records tool outputs without provider call ids; strict
        # Chat Completions endpoints reject role=tool without name/tool_call_id,
        # so present those outputs as user-role tool results.
        messages = [
            m if m.get("role") != "tool" or m.get("tool_call_id") or m.get("name")
            else {"role": "user",
                  "content": "[tool result] " + str(m.get("content", ""))}
            for m in request.messages
        ]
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
