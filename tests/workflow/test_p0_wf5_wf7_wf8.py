import pytest
from loom.workflow import BudgetSpec, BudgetLedger, sign_pause_token, verify_pause_token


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
