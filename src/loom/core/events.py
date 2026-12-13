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
    """Append-only run stream; every emitted event shares one monotonic seq."""
    def __init__(self, *, run_id: str | None = None) -> None:
        self._seq = 0
        self._events: list[Event] = []
        self.run_id = run_id

    def emit(self, level: EventLevel, kind: str, **data: Any) -> Event:
        self._seq += 1
        if self.run_id is not None:
            data.setdefault("run_id", self.run_id)
        event = Event(level=level, kind=kind, data=data, seq=self._seq)
        self._events.append(event)
        return event

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def stream(self, *, level: EventLevel | None = None) -> tuple[Event, ...]:
        """Return the run stream, optionally narrowed to one typed level."""
        return tuple(e for e in self._events if level is None or e.level == level)

    def run_stream(self) -> tuple[Event, ...]:
        return self.stream()


def to_ag_ui(event: Event) -> dict[str, Any]:
    """Map a core event to the small AG-UI-compatible envelope."""
    mapping = {"agent": "RUN", "turn": "STEP", "message": "TEXT", "tool": "TOOL"}
    return {"type": mapping[event.level], "name": event.kind, "seq": event.seq, **event.data}


def events_to_ag_ui(events: tuple[Event, ...] | list[Event]) -> list[dict[str, Any]]:
    return [to_ag_ui(event) for event in events]
