"""Deterministic model for examples and semantic tests."""
from collections.abc import Iterable, AsyncIterator
from loom.core.model import ModelEvent, ModelRequest

class ScriptedModel:
    def __init__(self, responses: Iterable[ModelEvent | str]):
        self._responses = list(responses)
        self.calls: list[ModelRequest] = []

    async def complete(self, request: ModelRequest) -> AsyncIterator[ModelEvent]:
        self.calls.append(request)
        for response in self._responses:
            if isinstance(response, ModelEvent):
                yield response
            elif isinstance(response, str):
                yield ModelEvent(kind="text", text=response)
            elif "tool_call" in response:
                call = response["tool_call"]
                yield ModelEvent(kind="tool_call", tool_name=call["name"], tool_args=call.get("arguments", {}))
            else:
                yield ModelEvent(kind="text", text=response.get("text", ""))
