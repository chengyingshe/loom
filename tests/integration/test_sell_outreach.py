from examples.sell_outreach_agent.backend import FakeSellBackend, Lead
from examples.sell_outreach_agent.engine import ApprovalRequired, BudgetExceeded, OutreachEngine
from examples.sell_outreach_agent.workflow import build_workflow, load_spec, spec_hash


def test_builder_and_json_same_hash():
    from loom.workflow.canonical import spec_hash as h
    assert h(build_workflow().spec) == h(load_spec()) == spec_hash()

def test_unconfirmed_zero_send():
    b, e = FakeSellBackend(), OutreachEngine(FakeSellBackend())
    lead = Lead("a@x.test", "A", "https://x.test")
    e.discover_and_save([lead]); draft = e.prepare(lead, "Hi")
    try: e.send(draft, approved=False, intent="a")
    except ApprovalRequired: pass
    assert not b.sent and not e.backend.sent

def test_suppression_blocks():
    b = FakeSellBackend(suppressed={"a@x.test"}); e = OutreachEngine(b)
    lead = Lead("a@x.test", "A", "https://x.test")
    try: e.prepare(lead, "Hi")
    except PermissionError: pass
    else: assert False
    assert not b.sent

def test_approved_text_equals_sent_text():
    b = FakeSellBackend(); e = OutreachEngine(b); lead = Lead("a@x.test", "A", "https://x.test")
    d = e.prepare(lead, "exact body"); out = e.send(d, approved=True, intent="a")
    assert out["body"] == d.body

def test_crash_recovery_does_not_resend():
    b = FakeSellBackend(); e = OutreachEngine(b); d = e.prepare(Lead("a@x.test", "A", "https://x.test"), "Hi")
    try: e.send(d, approved=True, intent="a", crash=True)
    except ConnectionError: pass
    e.recover_send(d, intent="a"); e.recover_send(d, intent="a")
    assert len(b.sent) == 1

def test_budget_failure_keeps_saved_leads():
    b = FakeSellBackend(); e = OutreachEngine(b, budget=1)
    e.discover_and_save([Lead("a@x.test", "A", "https://x.test")])
    try: e.discover_and_save([Lead("b@x.test", "B", "https://x.test"), Lead("c@x.test", "C", "https://x.test")])
    except BudgetExceeded as exc: assert exc.args[0]["code"] == "budget_exceeded"
    assert "a@x.test" in b.leads

def test_journal_rebuilds_audit_chain():
    e = OutreachEngine(FakeSellBackend()); lead = Lead("a@x.test", "A", "https://x.test")
    e.discover_and_save([lead]); d = e.prepare(lead, "Hi"); e.send(d, approved=True, intent="a")
    chain = e.journal.rebuild()
    assert [x["kind"] for x in chain] == ["lead_saved", "drafted", "approved", "send_outcome"]
    assert chain[-1]["body"] == "Hi"


def test_example_entry_runs_zero_key(capsys):
    from examples.sell_outreach_agent.sell_outreach_agent import main

    assert main() == 0
    output = capsys.readouterr().out
    assert "json_hash_matches: True" in output
    assert "sent: 1" in output
