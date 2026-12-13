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
