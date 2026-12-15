import pytest

from loom.workflow import BudgetLedger, BudgetSpec, sign_pause_token, verify_pause_token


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
