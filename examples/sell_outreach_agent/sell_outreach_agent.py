"""Zero-key executable sell outreach agent example."""
from __future__ import annotations

try:
    from .backend import FakeSellBackend, Lead
    from .engine import ApprovalRequired, OutreachEngine
    from .workflow import build_workflow, load_spec
except ImportError:  # direct ``python examples/.../sell_outreach_agent.py`` support
    from backend import FakeSellBackend, Lead
    from engine import ApprovalRequired, OutreachEngine
    from workflow import build_workflow, load_spec


def main() -> int:
    """Run the complete fake-backend flow and return a process status."""
    backend = FakeSellBackend(suppressed={"no@example.com"})
    engine = OutreachEngine(backend)
    lead = Lead("buyer@example.com", "Buyer", "https://example.com/evidence")
    engine.discover_and_save([lead])
    draft = engine.prepare(lead, "Hello Buyer, interested in a partnership?")
    try:
        engine.send(draft, approved=False, intent="lead-1")
    except ApprovalRequired:
        pass
    engine.send(draft, approved=True, intent="lead-1")
    workflow = build_workflow()
    spec_matches = load_spec().model_dump() == workflow.spec.model_dump()
    print("workflow_hash:", workflow.spec_hash)
    print("json_hash_matches:", spec_matches)
    print("sent:", len(backend.sent), "journal_events:", len(engine.journal.events))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
