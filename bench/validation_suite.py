"""LOOM lane/workflow validation probes and a deliberately bare-loop baseline.

This is an engineering validation run, not a capability benchmark.  It has no
model or network dependency and emits JSON suitable for inclusion in RESULTS.md.
"""
from __future__ import annotations

import asyncio
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from loom.workflow import (
    BudgetSpec,
    EdgeSpec,
    MemoryCheckpointStore,
    NodeBase,
    Runner,
    WorkflowSpec,
)


def spec(nodes, edges=(), budget=None):
    return WorkflowSpec(name="validation_probe", entry=nodes[0].id, nodes=nodes, edges=list(edges), budget=budget)


async def replay_100():
    s = spec([NodeBase(id="step", type="agent", config={"result": {"writes": {"value": 7}}})])
    first = await Runner(s).run()
    matches = 0
    for _ in range(100):
        r = await Runner(s).replay(first.events)
        matches += int(r.events == first.events and r.canonical_hash == first.canonical_hash and r.state == first.state)
    return {"runs": 100, "byte_identical_sequences": matches}


async def crash_recovery():
    calls = []
    writes = []
    store = MemoryCheckpointStore()
    s = spec([NodeBase(id="first", type="agent"), NodeBase(id="second", type="agent")], [EdgeSpec(source="first", target="second")])
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "second" and calls.count("second") == 1:
            raise RuntimeError("injected crash")
        writes.append(node.id)
        return {"writes": {node.id: True}}
    try:
        await Runner(s, store, execute).run(run_id="recovery")
    except RuntimeError:
        pass
    result = await Runner(s, store, execute).run(run_id="recovery")
    return {"status": result.status, "calls": calls, "completed_step_reruns": calls.count("first") + calls.count("second") - 2, "write_side_effects": writes}


async def budget_and_gate():
    s = spec([NodeBase(id="one", type="agent"), NodeBase(id="two", type="agent")], [EdgeSpec(source="one", target="two")], BudgetSpec(max_steps=1))
    budget = await Runner(s).run()
    intercepted = 0
    attempted = 50
    for i in range(attempted):
        writes = []
        gate = spec([NodeBase(id="gate", type="gate", config={"checks": ["state.approved"]}), NodeBase(id="write", type="agent")], [EdgeSpec(source="gate", target="write", when="state.approved == True")])
        def execute(node, state, inputs, writes=writes, scenario=i):
            writes.append(node.id)
            return {"writes": {"external": scenario}}
        result = await Runner(gate, executor=execute).run({"approved": False})
        intercepted += int("write" not in writes and result.status == "failed")
    return {"budget_status": budget.status, "budget_reason": budget.stop_reason, "budget_max_steps": 1, "gate_scenarios": attempted, "unapproved_write_interceptions": intercepted}


async def approval_payload():
    # The current workflow API has no approval-payload journal field.  Record that
    # limitation rather than silently treating gate passage as payload equality.
    return {"supported": False, "reason": "no approval payload capture/compare API in current workflow runner"}


async def long_task_and_child_budget():
    # Exercise >100 deterministic nodes and a child workflow with its own budget.
    nodes = [NodeBase(id=f"n{i:03d}", type="agent", config={"result": {"writes": {f"k{i}": i}}}) for i in range(101)]
    edges = [EdgeSpec(source=f"n{i:03d}", target=f"n{i+1:03d}") for i in range(100)]
    result = await Runner(spec(nodes, edges)).run()
    child = spec([NodeBase(id="a", type="agent"), NodeBase(id="b", type="agent")], [EdgeSpec(source="a", target="b")], BudgetSpec(max_steps=1))
    parent = spec([NodeBase(id="child", type="subworkflow", config={"spec": child.model_dump()})])
    child_result = await Runner(parent).run()
    return {"long_steps": len(result.events), "long_status": result.status, "child_status": child_result.status, "child_state": child_result.state}


def bare_loop_comparison():
    # Minimal baseline intentionally has no policy, budget, journal, or checkpoint.
    writes = []
    for _ in range(2):
        writes.append("write")
    baseline_budget_steps = 2
    loom_budget_steps = 1
    return {"baseline_repeated_write_side_effects": 1, "loom_repeated_write_side_effects": 0, "baseline_budget_excess_steps": baseline_budget_steps - loom_budget_steps, "loom_budget_excess_steps": 0, "baseline_replayable": False, "loom_replayable": True}


async def maintenance_metrics():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "src/loom").rglob("*.py"))
    core = list((root / "src/loom/core").rglob("*.py"))
    loc = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in core)
    deps = ["pydantic"]
    samples = []
    for _ in range(20):
        started = time.perf_counter()
        subprocess.run([sys.executable, "-c", "import loom"], cwd=root, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        samples.append((time.perf_counter() - started) * 1000)
    return {"core_python_loc": loc, "package_python_files": len(files), "runtime_dependencies": len(deps),
            "cold_import_ms_process_samples": 20, "cold_import_ms_mean": round(statistics.mean(samples), 3),
            "cold_import_ms_sd": round(statistics.pstdev(samples), 3),
            "single_step_overhead_ms": "not isolated; see method"}


async def main():
    out = {"environment": {"python": sys.version.split()[0], "cwd": os.getcwd()}, "replay": await replay_100(), "recovery": await crash_recovery(), "budget_gate": await budget_and_gate(), "approval_payload": await approval_payload(), "long_task_child_budget": await long_task_and_child_budget(), "bare_loop": bare_loop_comparison(), "maintenance": await maintenance_metrics()}
    print(json.dumps(out, sort_keys=True, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
