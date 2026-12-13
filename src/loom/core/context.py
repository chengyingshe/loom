"""Dependency-injected run context; nondeterminism enters here."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar
from uuid import uuid4

from .events import EventStream

DepsT = TypeVar("DepsT")

@dataclass
class RunContext(Generic[DepsT]):
    deps: DepsT | None = None
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    make_id: Callable[[], str] = lambda: str(uuid4())
    events: EventStream = field(default_factory=EventStream)
    metadata: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, Any] = field(default_factory=dict)

    def emit(self, level: str, kind: str, **data: Any):
        return self.events.emit(level, kind, **data)

    def offload(self, value: Any, *, threshold: int = 4096) -> Any:
        text = value if isinstance(value, str) else repr(value)
        if len(text) <= threshold:
            return value
        key = self.make_id()
        self.artifacts[key] = value
        return {"artifact_id": key, "size": len(text), "untrusted": True}

    def read_artifact(self, artifact_id: str) -> Any:
        return self.artifacts[artifact_id]

    @staticmethod
    def distill(value: Any, *, limit: int = 1000) -> str:
        text = str(value)
        return text if len(text) <= limit else text[:limit] + "…"
