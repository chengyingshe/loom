"""Offline evidence for the deep-agent middleware stack."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from loom import Budget, ScriptedModel, deep_agent
from loom.core.loop import CoreJournal
from loom.middleware import SummarizationMiddleware


async def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="loom-example-"))
    (root / "AGENTS.md").write_text("Keep durable notes.")
    (root / ".loom").mkdir()
    (root / ".loom" / "memory.md").write_text("seed memory")
    (root / "local-source.txt").write_text("offline source content")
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
    long_model = ScriptedModel([{"text": "x"} for _ in range(8)])
    long_journal = CoreJournal()
    long_agent = deep_agent(model=long_model, workspace=root,
                            middleware=[SummarizationMiddleware(max_messages=5, tail_messages=1, journal=long_journal)],
                            budget=Budget(steps=4))
    for i in range(8):
        await long_agent.run(f"history-{i}-" + "x" * 40)
    compacted = [event["kind"] for event in long_journal.events if event["kind"] == "history_compacted"]
    print("plan", [event["kind"] for event in agent.loop.journal.events if event["kind"].startswith("plan_")])
    print("memory", (root / ".loom" / "memory.md").read_text())
    print("compression", compacted)
    print("offload", long_agent.loop.context.metadata.get("offloaded_history", []))
    print("subagent", delegated)
    print("result", result.output)


if __name__ == "__main__":
    asyncio.run(main())
