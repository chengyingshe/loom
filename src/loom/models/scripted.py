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
            yield response if isinstance(response, ModelEvent) else ModelEvent(kind="text", text=response)
