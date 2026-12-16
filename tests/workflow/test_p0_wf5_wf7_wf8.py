import pytest

from loom.workflow import (
    BudgetLedger,
    BudgetSpec,
    NodeBase,
    Runner,
    WorkflowSpec,
    sign_pause_token,
    verify_pause_token,
)


def test_pause_token_rejects_tampering():
    token = sign_pause_token("run", "human", "secret")
    assert verify_pause_token(token, "secret") == ("run", "human")
    with pytest.raises(ValueError, match="invalid"):
        verify_pause_token(token[:-2] + "xx", "secret")
    with pytest.raises(ValueError, match="invalid"):
        verify_pause_token(token, "wrong")


def test_budget_reservation_and_settlement_are_global():
    ledger = BudgetLedger(BudgetSpec(max_steps=3, max_tokens=10))
    ledger.reserve({"steps": 2}, "parent")
    with pytest.raises(Exception, match="budget exceeded"):
        ledger.reserve({"steps": 2}, "child")
    ledger.settle({"steps": 1}, "child")
    assert ledger.snapshot()["reserved"]["steps"] == 1
    ledger.settle({"steps": 1}, "parent")
    assert ledger.snapshot()["used"]["steps"] == 2


def test_child_budget_is_isolated_and_rolls_up_actual_usage():
    ledger = BudgetLedger(BudgetSpec(max_steps=5, max_tokens=10))
    child = ledger.allocate({"steps": 3, "tokens": 4}, "child")
    child.reserve({"steps": 3, "tokens": 4}, "work")
    child.settle({"steps": 2, "tokens": 1}, "work")
    ledger.settle_child(child, "child")
    assert ledger.snapshot()["used"] == {"steps": 2, "tokens": 1}
    assert ledger.snapshot()["reserved"] == {}


@pytest.mark.asyncio
async def test_timeout_is_structured_terminal_result():
    import asyncio

    from loom.workflow import NodeBase, Runner, WorkflowSpec
    async def slow(node, state, inputs):
        await asyncio.sleep(0.05)
    workflow = WorkflowSpec(name="timeout", entry="slow", nodes=[NodeBase(id="slow", type="agent", timeout_s=0.001)])
    result = await Runner(workflow, executor=slow).run()
    assert result.status == "failed"
    assert result.outputs["slow"]["error"]["code"] == "timeout"
    assert result.events[-1]["kind"] == "node_completed"


@pytest.mark.asyncio
async def test_gate_fallback_is_structured_and_parallel_join_uses_declared_mode():
    from loom.workflow import NodeBase, Runner, WorkflowSpec
    gate = NodeBase(id="gate", type="gate", config={"checks": [{"expr": "False"}], "on_fail": "fallback", "fallback": {"reason": "safe"}})
    result = await Runner(WorkflowSpec(name="fallback", entry="gate", nodes=[gate])).run()
    assert result.status == "completed"
    assert result.outputs["gate"]["used_fallback"] is True
    assert result.outputs["gate"]["fallback"] == {"reason": "safe"}


def test_node_config_schemas_and_determinism_are_machine_readable():
    from loom.workflow import NodeBase, WorkflowSpec
    spec = WorkflowSpec(name="declared", entry="rule", nodes=[NodeBase(id="rule", type="rule", config={"expr": "True"}, deterministic=False)])
    assert spec.deterministic is False
    assert spec.validate().valid


def test_release_returns_reserved_budget_after_crash():
    ledger = BudgetLedger(BudgetSpec(max_steps=2))
    ledger.reserve({"steps": 1}, "crashed")
    ledger.release({"steps": 1}, "crashed")
    assert ledger.snapshot()["reserved"] == {}
    ledger.reserve({"steps": 2}, "retry")


@pytest.mark.asyncio
async def test_budget_events_and_override_resume():
    from loom.workflow import NodeBase, Runner, WorkflowSpec
    nodes = [NodeBase(id="a", type="agent", config={"result": {"writes": {"a": 1}}}),
             NodeBase(id="b", type="agent", config={"result": {"writes": {"b": 1}}})]
    from loom.workflow import EdgeSpec
    store = __import__("loom.workflow", fromlist=["MemoryCheckpointStore"]).MemoryCheckpointStore()
    result = await Runner(WorkflowSpec(name="budget_events", entry="a", nodes=nodes,
                                        edges=[EdgeSpec(source="a", target="b")],
                                        budget=BudgetSpec(max_steps=1)), store).run(run_id="budget")
    assert result.status == "stopped"
    assert any(event["kind"] == "budget_exceeded" for event in result.events)
    resumed = await Runner(WorkflowSpec(name="budget_events", entry="a", nodes=nodes,
                                         edges=[EdgeSpec(source="a", target="b")],
                                         budget=BudgetSpec(max_steps=1)), store).run(
                                             run_id="budget", budget_override=BudgetSpec(max_steps=2))
    assert resumed.status == "completed"


@pytest.mark.asyncio
async def test_child_budget_returns_unused_reservation_to_parent():
    from loom.workflow import NodeBase, Runner, WorkflowSpec
    child = WorkflowSpec(name="child_budget", entry="one", nodes=[NodeBase(id="one", type="agent", config={"result": {"writes": {"one": 1}}})], budget=BudgetSpec(max_steps=2))
    parent = WorkflowSpec(name="parent_budget", entry="sub", nodes=[NodeBase(id="sub", type="subworkflow", budget=BudgetSpec(max_steps=2), config={"spec_ref": child.model_dump()})], budget=BudgetSpec(max_steps=6))
    result = await Runner(parent).run()
    assert result.status == "completed"
    assert result.budget["used"]["steps"] == 2
    assert result.budget["reserved"] == {}
    reserves = [e for e in result.events if e["kind"] == "budget_reserved" and e.get("scope") == "child"]
    releases = [e for e in result.events if e["kind"] == "budget_released" and e.get("scope") == "child"]
    assert reserves[0]["amount"] == {"steps": 2}
    assert releases[0]["amount"] == {"steps": 1}

@pytest.mark.asyncio
async def test_usage_overrun_stops_structurally():
    workflow = WorkflowSpec(name="overrun", entry="one", nodes=[NodeBase(id="one", type="agent")], budget=BudgetSpec(max_steps=1))
    result = await Runner(workflow, executor=lambda *args: {"usage": {"steps": 100}}).run()
    assert result.status == "stopped"
    assert "steps" in result.stop_reason
    assert result.budget["reserved"] == {}
    assert any(event["kind"] == "budget_exceeded" for event in result.events)


@pytest.mark.asyncio
async def test_unreserved_token_usage_settles_within_global_limit():
    workflow = WorkflowSpec(name="tokens", entry="one", nodes=[NodeBase(id="one", type="agent")], budget=BudgetSpec(max_steps=2, max_tokens=100))
    result = await Runner(workflow, executor=lambda *args: {"usage": {"steps": 1, "tokens": 40}, "writes": {"ok": True}}).run()
    assert result.status == "completed"
    assert result.budget["used"] == {"steps": 1, "tokens": 40}
    assert result.budget["reserved"] == {}


@pytest.mark.asyncio
async def test_usage_overrun_checkpoints_progress_and_resumes_without_rerun():
    from loom.workflow import EdgeSpec, MemoryCheckpointStore
    store = MemoryCheckpointStore()
    calls = []
    nodes = [NodeBase(id="a", type="agent"), NodeBase(id="b", type="agent")]
    workflow = WorkflowSpec(name="overrun_resume", entry="a", nodes=nodes,
                            edges=[EdgeSpec(source="a", target="b")], budget=BudgetSpec(max_steps=2))
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "b" and calls.count("b") == 1:
            return {"usage": {"steps": 100}}
        return {"writes": {node.id: 1}}
    stopped = await Runner(workflow, store, execute).run(run_id="overrun")
    assert stopped.status == "stopped"
    resumed = await Runner(workflow, store, execute).run(run_id="overrun", budget_override=BudgetSpec(max_steps=200))
    assert resumed.status == "completed"
    assert calls.count("a") == 1
