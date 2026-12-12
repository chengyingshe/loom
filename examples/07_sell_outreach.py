"""Zero-key executable specification for sell outreach safety."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "integration" / "sell-outreach"))
from backend import FakeSellBackend, Lead
from engine import ApprovalRequired, OutreachEngine
from workflow import build_workflow, load_spec


def main():
    backend = FakeSellBackend(suppressed={"no@example.com"})
    engine = OutreachEngine(backend)
    lead = Lead("buyer@example.com", "Buyer", "https://example.com/evidence")
    engine.discover_and_save([lead])
    draft = engine.prepare(lead, "Hello Buyer, interested in a partnership?")
    try: engine.send(draft, approved=False, intent="lead-1")
    except ApprovalRequired: pass
    engine.send(draft, approved=True, intent="lead-1")
    print("workflow_hash:", build_workflow().spec_hash)
    print("json_hash_matches:", load_spec().model_dump() == build_workflow().spec.model_dump())
    print("sent:", len(backend.sent), "journal_events:", len(engine.journal.events))

if __name__ == "__main__": main()
