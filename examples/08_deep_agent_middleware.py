"""Offline evidence for the deep-agent middleware stack."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from loom import Budget, ScriptedModel, deep_agent


async def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="loom-example-"))
    (root / "AGENTS.md").write_text("Keep durable notes.")
    (root / ".loom").mkdir()
    (root / ".loom" / "memory.md").write_text("seed memory")
    child = deep_agent(model=ScriptedModel([{"text": "child offline"}]), budget=Budget(steps=2))
    model = ScriptedModel([
        {"tool_call": {"name": "write_plan", "arguments": {"steps": [{"id": "p1", "title": "Plan", "status": "in_progress"}]}}},
        {"tool_call": {"name": "write_memory", "arguments": {"content": "updated memory"}}},
        {"text": "done"},
    ])
    agent = deep_agent(model=model, workspace=root, subagents=[child], budget=Budget(steps=10))
    result = await agent.run("plan and remember")
    while hasattr(result, "resume"):
        result = await result.resume(result.pause_token, approve=True)
    delegated = await agent.loop.registry.get("agent_delegate").call(task="read")
    print("plan", [event["kind"] for event in agent.loop.journal.events if event["kind"].startswith("plan_")])
    print("memory", (root / ".loom" / "memory.md").read_text())
    print("compression", [event["kind"] for event in agent.loop.journal.events if "compact" in event["kind"]])
    print("subagent", delegated)
    print("result", result.output)


if __name__ == "__main__":
    asyncio.run(main())
