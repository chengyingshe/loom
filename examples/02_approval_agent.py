"""Approval, validated arguments, rejection, and EXPLORE policy example."""

from __future__ import annotations

import asyncio

try:
    from examples.model_config import print_model_mode
except ModuleNotFoundError:
    from model_config import print_model_mode
from loom import Budget, PolicyMode, ScriptedModel, simple_agent, tool
from loom.core import DeferredToolRequests

executed: list[str] = []


@tool(side_effect="write", requires_approval=True, idempotent=True)
async def write_note(path: str, body: str) -> str:
    """Write a note after a human approves the exact validated arguments."""
    executed.append(path)
    return f"saved {len(body)} bytes to {path}"


@tool(side_effect="write", requires_approval=False, idempotent=True)
async def explore_write_note(path: str, body: str) -> str:
    """A non-approval tool used to demonstrate EXPLORE policy denial."""
    executed.append(path)
    return f"saved {len(body)} bytes to {path}"


def write_request(path: str, body: str) -> dict[str, dict[str, dict[str, str]]]:
    return {"tool_call": {"name": "write_note", "arguments": {"path": path, "body": body}}}


async def main() -> None:
    # Approval semantics are deterministic; the scenarios do not depend on an LLM.
    print_model_mode(ScriptedModel([]))
    # Each scenario has its own queue.  This makes every model turn explicit:
    # tool call -> approval decision -> final text (or policy denial).
    approved_agent = simple_agent(
        model=ScriptedModel([write_request("approved.txt", "hello"), {"text": "The note was saved."}]),
        tools=[write_note],
        budget=Budget(steps=4),
    )
    approved = await approved_agent.run("Save hello to approved.txt")
    if not isinstance(approved, DeferredToolRequests):
        raise TypeError("approval scenario did not pause for approval")
    request = approved.requests[0]
    print("validated_args:", request.validated_args)
    approved = await approved_agent.resume(approved.pause_token, approve=True)
    print("approved:", approved.output)

    rejected_agent = simple_agent(
        model=ScriptedModel([write_request("rejected.txt", "no"), {"text": "The write was rejected."}]),
        tools=[write_note],
        budget=Budget(steps=4),
    )
    rejected = await rejected_agent.run("Save a rejected note")
    if not isinstance(rejected, DeferredToolRequests):
        raise TypeError("rejection scenario did not pause for approval")
    rejected = await rejected_agent.resume(
        rejected.pause_token, approve=False, reason="User declined this write"
    )
    print("rejected:", rejected.output)

    before_explore = len(executed)
    explore_agent = simple_agent(
        model=ScriptedModel([{"tool_call": {"name": "explore_write_note", "arguments": {"path": "explore.txt", "body": "blocked"}}}]),
        tools=[explore_write_note],
        policy=PolicyMode.EXPLORE,
        budget=Budget(steps=2),
    )
    denied = await explore_agent.run("Write a note without asking me")
    print("explore:", f"{denied.output}; explore_tool_executed: {len(executed) != before_explore}")


if __name__ == "__main__":
    asyncio.run(main())
