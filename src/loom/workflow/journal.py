"""Append-only journal with pending writes before state merge."""
import hashlib
import json
from copy import deepcopy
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

    def digest(self) -> str:
        payload = json.dumps(self.events, sort_keys=True, separators=(",", ":"), default=str).encode()
        return hashlib.sha256(payload).hexdigest()

    def fork(self, *, at_seq: int | None = None, run_id: str | None = None) -> "Journal":
        """Create an independent child journal from a prefix of this journal.

        ``at_seq`` is a half-open sequence boundary (the same convention as
        slicing): zero creates an empty child and ``len(events)`` copies all
        events. The child receives a final ``fork`` lineage event.
        """
        boundary = len(self.events) if at_seq is None else at_seq
        if not isinstance(boundary, int) or boundary < 0 or boundary > len(self.events):
            raise ValueError("fork sequence out of range")
        prefix = [deepcopy(event) for event in self.events[:boundary]]
        child = Journal(prefix)
        child.append("fork", parent_run_id=run_id, parent_seq=boundary, parent_digest=self.digest())
        return child

    def replay_to(self, state, seq: int | None = None):
        """Replay pending writes through an inclusive event sequence."""
        if seq is None:
            events = self.events
        else:
            if not isinstance(seq, int) or seq < 0 or seq >= len(self.events):
                raise ValueError("replay sequence out of range")
            events = self.events[: seq + 1]
        seen = set()
        for event in events:
            if event.get("kind") == "pending_writes":
                activation = event.get("activation_id")
                if activation is not None and activation in seen:
                    continue
                if activation is not None:
                    seen.add(activation)
                state.apply(event["writes"])
        return state
    def replay_writes(self, state):
        return self.replay_to(state)
