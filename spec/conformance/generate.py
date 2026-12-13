#!/usr/bin/env python3
"""Generate the frozen M0 conformance vectors using the Python reference."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


HASH_INPUTS = [
    ("empty-object", {}),
    ("empty-array", []),
    ("key-order", {"z": 1, "a": 2}),
    ("nested", {"b": [3, {"y": False, "x": None}], "a": "v"}),
    ("unicode", {"emoji": "🧵", "word": "编织"}),
    ("escaped", {"text": "line\nquote\"slash\\"}),
    ("integers", {"negative": -42, "zero": 0, "large": 9007199254740991}),
    ("fraction", {"value": 1.25}),
    ("array-order", [3, 2, 1]),
    ("approval-read", {"path": "README.md", "side_effect": "read"}),
    ("approval-write", {"content": "hello", "path": "a.txt", "side_effect": "write"}),
    ("mixed-keys", {"A": 1, "a": 2, "ä": 3}),
]


def policy_decision(case: dict[str, Any]) -> str:
    action = case["action"]
    if case.get("deny_rule"):
        return "deny"
    effect = action["args"].get("side_effect")
    if case["mode"] in ("explore", "dont_ask") and effect not in (None, "read"):
        return "deny"
    identity = [action["name"], digest(action["args"])]
    if identity in case.get("approvals", []):
        return "allow"
    if effect == "external":
        return "require_approval"
    return "allow"


def action(name: str = "tool", effect: str | None = None, **args: Any) -> dict[str, Any]:
    if effect is not None:
        args["side_effect"] = effect
    return {"kind": "tool", "name": name, "args": args}


base_cases = [
    ("default-read", "default", action(effect="read"), False),
    ("default-no-effect", "default", action(), False),
    ("default-write", "default", action(effect="write"), False),
    ("default-execute", "default", action(effect="execute"), False),
    ("default-external", "default", action(effect="external"), False),
    ("explore-read", "explore", action(effect="read"), False),
    ("explore-no-effect", "explore", action(), False),
    ("explore-write", "explore", action(effect="write"), False),
    ("explore-execute", "explore", action(effect="execute"), False),
    ("explore-external", "explore", action(effect="external"), False),
    ("dont-ask-read", "dont_ask", action(effect="read"), False),
    ("dont-ask-no-effect", "dont_ask", action(), False),
    ("dont-ask-write", "dont_ask", action(effect="write"), False),
    ("dont-ask-execute", "dont_ask", action(effect="execute"), False),
    ("dont-ask-external", "dont_ask", action(effect="external"), False),
    ("deny-read", "default", action(effect="read"), True),
    ("deny-external", "default", action(effect="external"), True),
    ("deny-no-effect", "default", action(), True),
]
POLICY_CASES = [
    {"id": ident, "mode": mode, "action": act, "deny_rule": deny, "approvals": []}
    for ident, mode, act, deny in base_cases
]
for ident, mode, act, mutate in [
    ("approved-external", "default", action("send", "external", to="a@example.test"), False),
    ("approval-arg-mismatch", "default", action("send", "external", to="b@example.test"), True),
    ("approved-write-default", "default", action("write", "write", path="a"), False),
    ("approved-write-explore-still-denied", "explore", action("write", "write", path="a"), False),
]:
    approved_args = dict(act["args"])
    if mutate:
        approved_args["to"] = "a@example.test"
    case = {"id": ident, "mode": mode, "action": act, "deny_rule": False,
            "approvals": [[act["name"], digest(approved_args)]]}
    POLICY_CASES.append(case)


def write(name: str, value: Any) -> None:
    (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def main() -> None:
    hashes = [{"id": ident, "input": value, "canonical": canonical_bytes(value).decode(), "sha256": digest(value)} for ident, value in HASH_INPUTS]
    policies = [dict(case, expected=policy_decision(case)) for case in POLICY_CASES]
    args = {"path": "notes.txt", "content": "hello", "side_effect": "write"}
    arg_hash = digest(args)
    common = {"run_id": "run-conformance-001"}
    events = [
        {"seq": 0, "kind": "run_started", **common, "timestamp": "2026-12-13T00:00:00Z", "data": {}},
        {"seq": 1, "kind": "budget_reserved", **common, "timestamp": "2026-12-13T00:00:01Z", "resource": "steps", "amount": 1},
        {"seq": 2, "kind": "tool_intent", **common, "timestamp": "2026-12-13T00:00:02Z", "call_id": "call-1", "name": "write_file", "args": args, "args_hash": arg_hash},
        {"seq": 3, "kind": "approval_pending", **common, "timestamp": "2026-12-13T00:00:03Z", "approval_id": "approval-1", "call_id": "call-1", "args_hash": arg_hash, "decision": "require_approval"},
        {"seq": 4, "kind": "approval_resolved", **common, "timestamp": "2026-12-13T00:00:04Z", "approval_id": "approval-1", "call_id": "call-1", "args_hash": arg_hash, "decision": "approved"},
        {"seq": 5, "kind": "tool_outcome", **common, "timestamp": "2026-12-13T00:00:05Z", "call_id": "call-1", "output": {"written": 5}},
        {"seq": 6, "kind": "budget_settled", **common, "timestamp": "2026-12-13T00:00:06Z", "resource": "steps", "amount": 1, "usage": {"steps": 1}},
        {"seq": 7, "kind": "rollback_started", **common, "timestamp": "2026-12-13T00:00:07Z", "target_seq": 1, "reason": "verification_failed"},
        {"seq": 8, "kind": "budget_released", **common, "timestamp": "2026-12-13T00:00:08Z", "resource": "per_tool", "amount": 1},
        {"seq": 9, "kind": "rollback_completed", **common, "timestamp": "2026-12-13T00:00:09Z", "target_seq": 1},
        {"seq": 10, "kind": "run_finished", **common, "timestamp": "2026-12-13T00:00:10Z", "reason": "rolled_back", "data": {}},
    ]
    write("hash-vectors.json", {"version": 1, "vectors": hashes})
    write("policy-vectors.json", {"version": 1, "vectors": policies})
    write("golden-journal.json", {"version": 1, "events": events, "sha256": digest(events)})


if __name__ == "__main__":
    main()
