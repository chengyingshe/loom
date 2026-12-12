"""Runnable deterministic engineering probes for LOOM's core guarantees.

This is a smoke suite, not a performance benchmark.  It uses only in-memory
state and deterministic executors, so it is safe to run in CI without keys.
"""
from __future__ import annotations

import asyncio

from loom.workflow import (
    BudgetSpec,
    EdgeSpec,
    MemoryCheckpointStore,
    NodeBase,
    Runner,
    WorkflowSpec,
)


def make_spec(nodes, edges=(), budget=None):
    return WorkflowSpec(
        name="engineering_probe",
        entry=nodes[0].id,
        nodes=nodes,
        edges=list(edges),
        budget=budget,
    )


async def replay_probe() -> None:
    spec = make_spec([NodeBase(id="step", type="agent", config={"result": {"writes": {"value": 7}}})])
    first = await Runner(spec).run()
    replay = await Runner(spec).replay(first.events)
    assert replay.state == first.state
    assert replay.canonical_hash == first.canonical_hash
    assert replay.events == first.events


async def crash_probe() -> None:
    calls: list[str] = []
    store = MemoryCheckpointStore()
    nodes = [NodeBase(id="first", type="agent"), NodeBase(id="second", type="agent")]
    spec = make_spec(nodes, [EdgeSpec(source="first", target="second")])

    def executor(node, state, inputs):
        calls.append(node.id)
        if node.id == "second" and calls.count("second") == 1:
            raise RuntimeError("probe crash")
        return {"writes": {node.id: True}}

    try:
        await Runner(spec, store, executor).run(run_id="crash")
    except RuntimeError:
        pass
    else:
        raise AssertionError("crash probe did not raise")
    result = await Runner(spec, store, executor).run(run_id="crash")
    assert result.status == "completed"
    assert calls == ["first", "second", "second"]
    assert result.state == {"first": True, "second": True}


async def budget_probe() -> None:
    nodes = [NodeBase(id="one", type="agent"), NodeBase(id="two", type="agent")]
    result = await Runner(
        make_spec(nodes, [EdgeSpec(source="one", target="two")], BudgetSpec(max_steps=1))
    ).run()
    assert result.status == "stopped"
    assert result.stop_reason == "budget exceeded: steps"


async def gate_probe() -> None:
    writes: list[str] = []
    nodes = [NodeBase(id="gate", type="gate", config={"checks": ["state.approved"]}), NodeBase(id="write", type="agent")]
    edges = [EdgeSpec(source="gate", target="write", when="state.approved == True")]
    spec = make_spec(nodes, edges)

    def executor(node, state, inputs):
        writes.append(node.id)
        return {"writes": {"written": True}}

    denied = await Runner(spec, executor=executor).run({"approved": False})
    assert denied.status == "failed"
    assert "write" not in writes
    approved = await Runner(spec, executor=executor).run({"approved": True})
    assert approved.status == "completed"
    assert writes[-1] == "write"


async def main() -> None:
    probes = [("replay", replay_probe), ("crash", crash_probe), ("budget", budget_probe), ("gate", gate_probe)]
    for name, probe in probes:
        await probe()
        print(f"{name}: PASS")
    print("engineering suite: PASS (4 probes)")


if __name__ == "__main__":
    asyncio.run(main())
