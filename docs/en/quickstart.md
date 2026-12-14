# Quickstart

Requires Python 3.11 or newer. Once the first release is published, install from PyPI:

```bash
pip install loom-runtime  # available after the v0.0.1 release
```

For development from source:

```bash
git clone https://github.com/chengyingshe/loom.git
cd loom
uv sync --extra dev
```

## Hello agent (zero key)

```bash
uv run python examples/01_hello_agent.py
```

This runs against the deterministic `ScriptedModel` — no API key needed. The example is the executable specification for the minimal API:

```python
from loom import Budget, ScriptedModel, simple_agent, tool

@tool(side_effect="read")
async def search(query: str) -> list[str]:
    """Return a small set of search results."""
    return [f"result for {query}"]

agent = simple_agent(model=ScriptedModel([...]), tools=[search],
                     budget=Budget(tokens=20_000, steps=10))
result = await agent.run("查一下 LOOM 框架的设计要点")
print(result.output, result.usage)
```

Shrink the budget and the run terminates structurally with `budget_exceeded` instead of running away.

## Approval agent

```bash
uv run python examples/02_approval_agent.py
```

A write tool pauses the run with a `DeferredToolRequests` payload showing validated arguments. Approving resumes from that exact call — the model and completed tools do not rerun. Rejecting feeds a structured refusal back so the model can replan. In `EXPLORE` policy mode, write tools are denied outright.

## Research workflow

```bash
uv run python examples/03_research_workflow.py
```

Builder orchestration: plan → parallel search/fetch → join → write → gate retry → human approval → publish. The same workflow as JSON (`examples/03_research_workflow.json`) hashes to the identical `spec_hash`.

## Tests

```bash
uv run --extra dev pytest -x -q
```
