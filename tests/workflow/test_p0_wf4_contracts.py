import pytest

from loom.workflow import (
    BudgetSpec,
    MemoryCheckpointStore,
    NodeBase,
    Runner,
    WorkflowSpec,
)


def make(nodes, edges=(), budget=None):
    return WorkflowSpec(name="wf4_contract", entry=nodes[0].id, nodes=nodes, edges=list(edges), budget=budget)


@pytest.mark.asyncio
async def test_all_ten_node_types_are_deterministic_for_same_input():
    configs = {
        "rule": {"expr": "True"}, "skill": {"result": {"kind": "skill"}},
        "llm": {"result": {"kind": "llm"}}, "agent": {"result": {"kind": "agent"}},
        "gate": {"checks": [{"expr": "True"}]}, "human": {"prompt": "ok"},
        "branch": {"condition": True}, "parallel": {"join": "all"},
        "loop": {"max_rounds": 1}, "subworkflow": {},
    }
    for node_type, config in configs.items():
        node = NodeBase(id="n", type=node_type, config=config)
        if node_type == "human":
            first = await Runner(make([node])).run({"human_response": {"ok": True}})
            second = await Runner(make([node])).run({"human_response": {"ok": True}})
        else:
            first = await Runner(make([node])).run()
            second = await Runner(make([node])).run()
        assert first.status == second.status == "completed"
        assert first.outputs == second.outputs
        assert [e["kind"] for e in first.events] == [e["kind"] for e in second.events]


@pytest.mark.asyncio
async def test_gate_retry_is_bounded_then_uses_fallback():
    node = NodeBase(id="gate", type="gate", config={"checks": [{"expr": False}], "on_fail": "retry", "max_retries": 2, "fallback": {"safe": True}})
    result = await Runner(make([node])).run()
    assert result.status == "completed"
    assert result.outputs["gate"] == {"safe": True}
    assert [e["kind"] for e in result.events].count("node_retry") == 2


@pytest.mark.asyncio
async def test_pending_write_checkpoint_recovers_without_repeating_writer():
    store = MemoryCheckpointStore()
    node = NodeBase(id="write", type="skill")
    calls = 0
    def writer(node, state, inputs):
        nonlocal calls
        calls += 1
        return {"writes": {"count": 1}, "output": {"ok": True}}
    runner = Runner(make([node]), store, writer)
    with pytest.raises(RuntimeError):
        # Simulate a crash after the intent is persisted.
        original = store.save
        def crash(run_id, snapshot):
            original(run_id, snapshot)
            raise RuntimeError("crash")
        store.save = crash
        await runner.run(run_id="write")
    store.save = original
    # The crash checkpoint contains the intent and the completed node is
    # recovered without invoking the writer a second time.
    resumed = await runner.run(run_id="write")
    assert resumed.status == "completed"
    assert resumed.state["count"] == 1
    assert calls == 1


@pytest.mark.asyncio
async def test_pause_resume_budget_has_no_double_reservation():
    node = NodeBase(id="ask", type="human", config={"prompt": "approve"})
    store = MemoryCheckpointStore()
    workflow = make([node], budget=BudgetSpec(max_steps=1))
    paused = await Runner(workflow, store).run(run_id="budget")
    assert paused.status == "paused"
    assert paused.events[-1]["kind"] == "human_pending"
    resumed = await Runner(workflow, store).run({"human_response": {"ok": True}}, run_id="budget")
    assert resumed.status == "completed"
    assert resumed.state["ok"] is True
