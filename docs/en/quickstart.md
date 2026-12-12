# Quickstart

LOOM targets Python 3.11+ and uses `uv` for development:

```bash
uv sync --extra dev
uv run python examples/01_hello_agent.py
```

The hello example uses `ScriptedModel` by default, so no API key is needed. Set
`LOOM_REAL_MODEL=1` only when the provider environment is configured locally.

Next, inspect `examples/02_approval_agent.py` for validated write arguments and
`examples/03_research_workflow.py` for the WorkflowSpec shape. Core and Workflow
APIs are still under active P0 implementation.
