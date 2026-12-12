"""The deliberately narrow model protocol."""
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Protocol

@dataclass(frozen=True)
class ModelRequest:
    messages: list[dict[str, str]]
    tools: list[dict[str, Any]] = field(default_factory=list)

@dataclass(frozen=True)
class ModelEvent:
    kind: str
    text: str = ""
    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)

class Model(Protocol):
    def complete(self, request: ModelRequest) -> AsyncIterator[ModelEvent]: ...
