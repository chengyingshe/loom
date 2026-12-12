"""Typed event stream with deterministic sequence allocation."""
from dataclasses import dataclass, field
from typing import Any, Literal

EventLevel = Literal["agent", "turn", "message", "tool"]

@dataclass(frozen=True)
class Event:
    level: EventLevel
    kind: str
    data: dict[str, Any] = field(default_factory=dict)
    seq: int = 0

    @property
    def text(self) -> str:
        """Compatibility view for consumers that inspect textual events."""
        return str(self.data.get("text", ""))

class EventStream:
    def __init__(self) -> None:
        self._seq = 0
        self._events: list[Event] = []

    def emit(self, level: EventLevel, kind: str, **data: Any) -> Event:
        self._seq += 1
        event = Event(level=level, kind=kind, data=data, seq=self._seq)
        self._events.append(event)
        return event

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)
