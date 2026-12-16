"""Append-only journal with pending writes before state merge."""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Journal:
    events: list[dict[str, Any]] = field(default_factory=list)
    def append(self, kind: str, **data):
        event = {"seq": len(self.events), "kind": kind, **data}; self.events.append(event); return event
    def pending(self, activation_id: str, writes: dict[str, Any], output: dict[str, Any] | None = None):
        event = self.append("pending_writes", activation_id=activation_id, writes=writes)
        if output is not None:
            event["output"] = output
        return event
    def outcome(self, activation_id: str, outputs: dict[str, Any], inputs: dict[str, Any] | None = None):
        event = self.append("node_completed", activation_id=activation_id, outputs=outputs)
        if inputs is not None:
            event["inputs"] = inputs
        return event
    def replay_writes(self, state):
        for event in self.events:
            if event["kind"] == "pending_writes": state.apply(event["writes"])
        return state
