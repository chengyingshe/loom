"""Minimal agent example (zero-key by default).

Run with ``python examples/01_hello_agent.py``.  Set ``LOOM_REAL_MODEL=1``
(and the provider's normal environment configuration) to exercise a real
model; CI always uses the deterministic ScriptedModel path.
"""

from __future__ import annotations

import asyncio
import os

from loom import Budget, ScriptedModel, simple_agent, tool


@tool(side_effect="read")
async def search(query: str) -> list[str]:
    """Return a small set of search results."""
    return [f"result for {query}"]


def make_model() -> object:
    if os.getenv("LOOM_REAL_MODEL"):
        # The provider/model configuration is intentionally resolved by LOOM;
        # credentials never appear in this example or in the journal.
        from loom.models import OpenAICompatibleModel

        return OpenAICompatibleModel.from_env()
    return ScriptedModel(
        [
            {"tool_call": {"name": "search", "arguments": {"query": "LOOM"}}},
            {"text": "LOOM is replayable, gated, and budgeted."},
        ]
    )


async def main() -> None:
    model = make_model()
    agent = simple_agent(
        model=model, tools=[search], budget=Budget(tokens=20_000, steps=10)
    )
    result = await agent.run("查一下 LOOM 框架的设计要点")
    print(result.output)
    print(result.usage)


if __name__ == "__main__":
    asyncio.run(main())
