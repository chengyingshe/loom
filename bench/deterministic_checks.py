"""Repeatable, zero-network checks for approval and context determinism.

Run with ``uv run python bench/deterministic_checks.py`` from the repository root.
The checks use only ScriptedModel and in-memory RunContext; no model or network is
called.
"""
from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from loom import Budget, ScriptedModel, simple_agent, tool
from loom.core import DeferredToolRequests, RunContext


@tool(side_effect="write", requires_approval=True, idempotent=True)
async def _write_note(path: str, body: str) -> str:
    return f"saved {len(body)} bytes to {path}"


def _approval_request(path: str, body: str) -> dict[str, Any]:
    return {"tool_call": {"name": "_write_note", "arguments": {"path": path, "body": body}}}


async def _capture_approval_payload(path: str, body: str) -> str:
    agent = simple_agent(
        model=ScriptedModel([_approval_request(path, body)]),
        tools=[_write_note],
        budget=Budget(steps=2),
    )
    paused = await agent.run("Prepare the note for approval.")
    if not isinstance(paused, DeferredToolRequests):
        raise AssertionError(f"expected approval pause, got {type(paused).__name__}")
    # DeferredToolRequests exposes the exact validated arguments that approval
    # presents and resume executes; the pause token is intentionally excluded.
    payload = paused.validated_args
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


async def check_approval_payload(repetitions: int = 25) -> dict[str, Any]:
    payloads = [await _capture_approval_payload("reports/result.txt", "exact approved body") for _ in range(repetitions)]
    unique = len(set(payloads))
    return {
        "repetitions": repetitions,
        "identical": unique == 1,
        "unique_payloads": unique,
        "payload_sha256": __import__("hashlib").sha256(payloads[0].encode()).hexdigest(),
    }


def check_context_offload(repetitions: int = 100) -> dict[str, Any]:
    context = RunContext(make_id=lambda: f"artifact-{len(context.artifacts) + 1}")
    values = [f"offloaded payload {index:03d}: " + ("x" * (64 + index)) for index in range(repetitions)]
    recovered = []
    for value in values:
        reference = context.offload(value, threshold=8)
        recovered.append(context.read_artifact(reference["artifact_id"]))
    exact = recovered == values
    return {
        "repetitions": repetitions,
        "exact": exact,
        "artifacts": len(context.artifacts),
        "mismatches": sum(left != right for left, right in zip(values, recovered)),
    }


async def main() -> int:
    approval = await check_approval_payload()
    offload = check_context_offload()
    result = {"approval_payload": approval, "context_offload": offload}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if approval["identical"] and offload["exact"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
