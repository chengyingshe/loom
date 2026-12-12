"""Dependency-injected run context; nondeterminism enters here."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4
from .events import EventStream

@dataclass
class RunContext:
    deps: Any = None
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    make_id: Callable[[], str] = lambda: str(uuid4())
    events: EventStream = field(default_factory=EventStream)
    metadata: dict[str, Any] = field(default_factory=dict)

    def emit(self, level: str, kind: str, **data: Any):
        return self.events.emit(level, kind, **data)
