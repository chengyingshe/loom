"""Cross-language M0 conformance vectors, self-verified by Python."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).parents[1]
CONFORMANCE = ROOT / "spec" / "conformance"
_spec = importlib.util.spec_from_file_location("generate_conformance", CONFORMANCE / "generate.py")
assert _spec and _spec.loader
module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(module)


def load(name: str):
    return json.loads((CONFORMANCE / name).read_text())


def test_hash_vectors_are_canonical_and_self_consistent():
    vectors = load("hash-vectors.json")["vectors"]
    assert len(vectors) >= 10
    for vector in vectors:
        canonical = module.canonical_bytes(vector["input"])
        assert canonical.decode() == vector["canonical"]
        assert hashlib.sha256(canonical).hexdigest() == vector["sha256"]


def test_policy_vectors_match_reference_decision_order():
    vectors = load("policy-vectors.json")["vectors"]
    assert len(vectors) >= 20
    for vector in vectors:
        assert module.policy_decision(vector) == vector["expected"], vector["id"]


def test_golden_journal_is_contiguous_frozen_and_digest_valid():
    golden = load("golden-journal.json")
    events = golden["events"]
    schema = load("../journal-schema.json")
    frozen = set(schema["properties"]["kind"]["enum"])
    assert [event["seq"] for event in events] == list(range(len(events)))
    assert all(event["kind"] in frozen for event in events)
    assert {"approval_pending", "approval_resolved", "rollback_started", "rollback_completed", "budget_reserved", "budget_settled"} <= {e["kind"] for e in events}
    assert module.digest(events) == golden["sha256"]
    intents = {e["call_id"]: e for e in events if e["kind"] == "tool_intent"}
    for event in events:
        if event["kind"] in {"approval_pending", "approval_resolved"}:
            assert event["args_hash"] == intents[event["call_id"]]["args_hash"]
