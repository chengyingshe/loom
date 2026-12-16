"""Deep-agent delegation with no provider key required."""
from __future__ import annotations

import asyncio

try:
    from examples.model_config import make_model
except ModuleNotFoundError:
    from model_config import make_model
from loom import Budget, deep_agent


async def main() -> None:
    child = deep_agent(
        model=make_model([{"text": "Child completed the read-only task."}]),
        budget=Budget(steps=3),
    )
    parent = deep_agent(
        model=make_model([
            {"tool_call": {"name": "agent_delegate", "arguments": {"task": "Inspect the project"}}},
            {"text": "Delegation complete."},
        ]),
        subagents=[child],
        budget=Budget(steps=5),
    )
    result = await parent.run("Delegate an inspection")
    print(result.output)
    print(result.usage)


if __name__ == "__main__":
    asyncio.run(main())
