"""Approval, validated arguments, rejection, and EXPLORE policy example."""

from __future__ import annotations

import asyncio

from loom import Budget, PolicyMode, ScriptedModel, simple_agent, tool
from loom.core import DeferredToolRequests


@tool(side_effect="write", requires_approval=True, idempotent=True)
async def write_note(path: str, body: str) -> str:
    """Write a note after a human approves the exact validated arguments."""
    return f"saved {len(body)} bytes to {path}"


async def main() -> None:
    model = ScriptedModel(
        [
            {"tool_call": {"name": "write_note", "arguments": {"path": "notes.txt", "body": "hello"}}},
            {"text": "The note was saved."},
            {"text": "I will not write while EXPLORE mode is active."},
        ]
    )
    agent = simple_agent(model=model, tools=[write_note], budget=Budget(steps=6))

    run = await agent.run("Save hello to notes.txt")
    if isinstance(run, DeferredToolRequests):
        request = run.requests[0]
        print("validated_args:", request.validated_args)
        run = await agent.resume(run.pause_token, approve=True)
    print("approved:", run.output)

    rejected = await agent.run("Save a second note")
    if isinstance(rejected, DeferredToolRequests):
        rejected = await agent.resume(
            rejected.pause_token, approve=False, reason="User declined this write"
        )
    print("rejected:", rejected.output)

    explore = simple_agent(
        model=model, tools=[write_note], policy=PolicyMode.EXPLORE, budget=Budget(steps=2)
    )
    denied = await explore.run("Write a note without asking me")
    print("explore:", denied.output)


if __name__ == "__main__":
    asyncio.run(main())
