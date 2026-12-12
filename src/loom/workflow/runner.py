"""Small deterministic graph runner with checkpoint-aware completion."""
from __future__ import annotations
from dataclasses import dataclass
from .checkpoint import checkpoint_store
from .journal import Journal
from .state import StateStore

@dataclass
class WorkflowResult:
    status: str
    state: dict
    journal_ref: str
    events: list[dict]

class Runner:
    def __init__(self, spec, checkpoint_store=None):
        self.spec, self.store = spec, checkpoint_store
    async def run(self, inputs=None, run_id="run"):
        cp = checkpoint_store(self.store); snap = cp.load(run_id)
        state = StateStore({**(inputs or {}), **(snap or {}).get("state", {})})
        done = set((snap or {}).get("done", [])); journal = Journal((snap or {}).get("events", []))
        nodes = {n.id: n for n in self.spec.nodes}; incoming = {n.id: [] for n in self.spec.nodes}
        for edge in self.spec.edges:
            # Retry edges are control-flow alternatives, not prerequisites.
            if edge.kind != "retry":
                incoming.setdefault(edge.target, []).append(edge)
        while len(done) < len(nodes):
            ready = []
            for node in self.spec.nodes:
                if node.id in done:
                    continue
                edges = incoming[node.id]
                # Multiple incoming flow edges have OR semantics. A parallel
                # marker is represented by its explicit join node in the IR;
                # this lightweight runner records deterministic completion.
                if not edges or any(e.source in done for e in edges):
                    ready.append(node)
            if not ready:
                return WorkflowResult("failed", state.snapshot(), run_id, journal.events)
            node = sorted(ready, key=lambda x: x.id)[0]
            if node.when and node.when in ("false", "0"): journal.append("node_skipped", node_id=node.id)
            else: journal.append("node_completed", node_id=node.id, outputs={})
            done.add(node.id); cp.save(run_id, {"state": state.snapshot(), "done": sorted(done), "events": journal.events})
        return WorkflowResult("completed", state.snapshot(), run_id, journal.events)
