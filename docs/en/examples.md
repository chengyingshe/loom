# Examples

The executable examples are the API contract for the early runtime. Run them from
the repository root with Python 3.11+:

```bash
export PYTHONPATH=src
python examples/01_hello_agent.py
python examples/02_approval_agent.py
python examples/03_research_workflow.py
```

## 1. Hello agent

[`01_hello_agent.py`](https://github.com/chengyingshe/loom/blob/main/examples/01_hello_agent.py)
shows a small `simple_agent` with a typed tool, a deterministic `ScriptedModel`, and
a hard `Budget`. It runs without credentials. Set `LOOM_REAL_MODEL=1` only when a
provider is configured in the environment.

## 2. Approval and policy

[`02_approval_agent.py`](https://github.com/chengyingshe/loom/blob/main/examples/02_approval_agent.py)
shows validated arguments before approval, continuation after approval, a rejection
branch, and EXPLORE mode refusing a write without executing the tool.

## 3. Research workflow

[`03_research_workflow.py`](https://github.com/chengyingshe/loom/blob/main/examples/03_research_workflow.py)
builds a plan → parallel collection → join → write → quality gate → human approval →
publish workflow. Its JSON fixture is checked against the builder's canonical spec.

All three examples are executed in CI, so they remain runnable as the public API
changes.
