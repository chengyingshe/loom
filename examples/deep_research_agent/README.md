# Deep research agent

This demo is a real, runnable LOOM workflow: it plans subquestions, searches them concurrently with a read-only DuckDuckGo (`ddgs`) tool, fetches pages (using snippets on failure), numbers evidence, and asks a model for a Markdown report with conclusions and uncertainty.

```text
plan -> search_parallel (q1 || q2 || q3) -> evidence -> synthesize
             | read-only policy + rate limit       | journal/checkpoint
             +-------------- hard step/token/tool budget
```

Run without credentials:

```bash
PYTHONPATH=src python examples/deep_research_agent/research.py
```

For one controlled real run, set `LOOM_REAL_MODEL=1`. The program reads `SUB2API_KEY` and `SUB2API_BASE_URL` from `/home/ubuntu/.tryon-prod.env` in memory, uses `gpt-5.6-sol`, and never prints or writes the key:

```bash
LOOM_REAL_MODEL=1 PYTHONPATH=src python examples/deep_research_agent/research.py > examples/deep_research_agent/sample_report.md
```

The default `ScriptedModel` keeps the structure testable with zero keys. A run can be resumed with a LOOM checkpoint store, and its journal can be passed to `Runner.replay` for deterministic state reconstruction. The demo intentionally treats web content as untrusted evidence: it is never executed, and search/fetch are read-only tools.

## Sample output

`sample_report.md` is the checked-in output of a real-mode run. Network evidence providers can time out in restricted environments; in that case the report explicitly records uncertainty and preserves the workflow's completed journal rather than pretending the provider answered.
