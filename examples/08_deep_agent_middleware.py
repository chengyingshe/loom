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
    model = ScriptedModel([
        {"tool_call": {"name": "write_plan", "arguments": {"steps": [{"id": "p1", "title": "Plan", "status": "in_progress"} ]}}},
        {"tool_call": {"name": "write_memory", "arguments": {"content": "updated memory"}}},
        {"text": "done"},
    ])
    agent = deep_agent(model=model, workspace=root, budget=Budget(steps=10))
    await agent.run("plan and remember")
    pending = await agent.run("write memory")
    if hasattr(pending, "resume"):
        result = await pending.resume(pending.pause_token, approve=True)
    else:
        result = pending
    print("plan", agent.loop.journal.events)
    print("memory", (root / ".loom" / "memory.md").read_text())
    print("messages", len(model.calls[-1].messages))
    print("subagent", {"status": "not configured", "output": ""})
    print("result", result.output)


if __name__ == "__main__":
    asyncio.run(main())
