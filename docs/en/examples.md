# Examples

The executable examples are the API contract for the early runtime. Run them from
the repository root with Python 3.11+:

```bash
export PYTHONPATH=src
python examples/01_hello_agent.py
python examples/02_approval_agent.py
python examples/03_research_workflow.py
python examples/04_deep_agent_task.py
python examples/05_mcp_and_skills.py
python examples/06_studio_roundtrip.py
python examples/07_sell_outreach.py
python examples/deep_research_agent/research.py
python examples/medical_assistant/medical_assistant.py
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

## 4. Deep-agent harness

[`04_deep_agent_task.py`](https://github.com/chengyingshe/loom/blob/main/examples/04_deep_agent_task.py) exercises the completed P1
preset with deterministic planning and filesystem memory.

## 5. MCP and Skills

[`05_mcp_and_skills.py`](https://github.com/chengyingshe/loom/blob/main/examples/05_mcp_and_skills.py) demonstrates local MCP discovery,
trust re-approval on description changes, and sandboxed Skills execution.

## 6. Studio round trip

[`06_studio_roundtrip.py`](https://github.com/chengyingshe/loom/blob/main/examples/06_studio_roundtrip.py) imports, edits, exports, and
independently executes a WorkflowSpec while preserving its canonical hash.

## 7. Sell outreach

[`07_sell_outreach.py`](https://github.com/chengyingshe/loom/blob/main/examples/07_sell_outreach.py) demonstrates human-confirmed sending,
suppression re-checks, and idempotent approved payloads.

## Demos

The [`deep_research_agent`](https://github.com/chengyingshe/loom/blob/main/examples/deep_research_agent/) and
[`medical_assistant`](https://github.com/chengyingshe/loom/blob/main/examples/medical_assistant/) directories contain deterministic,
local-fixture demos that make no network or model calls.

All seven examples and both demos are executable specifications; tests keep them runnable as
the public API changes.
