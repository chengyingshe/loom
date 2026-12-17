"""Deep-agent delegation with no provider key required."""
from __future__ import annotations

import asyncio

try:
    from examples.model_config import print_model_mode
except ModuleNotFoundError:
    from model_config import print_model_mode
from loom import Budget, ScriptedModel, deep_agent


async def main() -> None:
    child = deep_agent(
        model=ScriptedModel([{"text": "Child completed the read-only task."}]),
        budget=Budget(steps=3),
    )
    parent_model = ScriptedModel([
        {"tool_call": {"name": "agent_delegate", "arguments": {"task": "Inspect the project"}}},
        {"text": "Delegation complete."},
    ])
    print_model_mode(parent_model)
    parent = deep_agent(model=parent_model, subagents=[child], budget=Budget(steps=5))
    result = await parent.run("Delegate an inspection")
    print(result.output)
    print(result.usage)


if __name__ == "__main__":
    asyncio.run(main())
