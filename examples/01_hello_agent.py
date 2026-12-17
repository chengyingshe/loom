"""Minimal agent example (zero-key by default).

Run with ``python examples/01_hello_agent.py``.  Set ``LOOM_REAL_MODEL=1``
(and the provider's normal environment configuration) to exercise a real
model; CI always uses the deterministic ScriptedModel path.
"""

from __future__ import annotations

import asyncio

try:
    from examples.model_config import make_model, print_model_mode
except ModuleNotFoundError:
    from model_config import make_model, print_model_mode
from loom import Budget, simple_agent, tool


@tool(side_effect="read")
async def search(query: str) -> list[str]:
    """Return a small set of search results."""
    return [f"result for {query}"]


def build_model() -> object:
    return make_model([
        {"tool_call": {"name": "search", "arguments": {"query": "LOOM"}}},
        {"text": "LOOM is replayable, gated, and budgeted."},
    ])


async def main() -> None:
    model = build_model()
    print_model_mode(model)
    agent = simple_agent(
        model=model, tools=[search], budget=Budget(tokens=100_000, steps=10)
    )
    result = await agent.run(
        "Use the search tool exactly once to look up LOOM, then summarize the result."
    )
    print(result.output)
    print(result.usage)


if __name__ == "__main__":
    asyncio.run(main())
