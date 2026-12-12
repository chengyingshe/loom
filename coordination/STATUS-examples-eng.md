# Examples + Engineering status

- Branch: `lane/examples-eng`
- Updated: 2026-12-12

## Current task

Implement Examples 1–3 as executable API specifications, benchmark pre-registration,
then repository engineering and bilingual documentation scaffolding. `src/loom/` is
out of scope and remains untouched.

## Completed

- Read coordination rules and PRD, benchmark, development, complete-design, and IR design documents.
- Added `examples/01_hello_agent.py` with zero-key ScriptedModel path, real-model switch, tool contract, and budget.
- Added `examples/02_approval_agent.py` with validated approval, approve/reject paths, and EXPLORE denial.
- Added `examples/03_research_workflow.py` plus JSON spec fixture for plan/parallel/join/write/gate/human/publish.
- Added `bench/PREREGISTRATION.md` with task sets, conditions, seeds, budgets, metrics, and decision rules.
- Added `coordination/REQUESTS.md` for unresolved public API names.

## Validation and completion

- Example 2 now uses independent scripted queues for approved, rejected, and EXPLORE scenarios.
- The approved path consumes tool call → approval → final text; the rejected path consumes
  tool call → `DeferredToolRequests` → `resume(approve=False)` → final text.
- EXPLORE produces a structured policy-denial message and proves the write tool was not run.
- CI now runs Examples 1–3 as real commands, in addition to tests and compile checks.
- Python syntax, JSON, YAML, and all three executable examples passed locally (exit 0).

## Round 5 validation output

```text
Example 1: LOOM is replayable, gated, and budgeted.
Example 2: validated_args: {'path': 'approved.txt', 'body': 'hello'}
           approved: The note was saved.
           rejected: The write was rejected.
           explore: tool denied: write_note; explore_tool_executed: False
Example 3: status and journal reference printed successfully.
```

## Round 6 completed

- Added `bench/engineering_suite.py`: runnable replay, crash recovery, budget, and gate probes.
- CI now runs the engineering suite and validates every `.github/workflows/*.yml` file with PyYAML.
- Added bilingual docs Example pages and linked them in the MkDocs navigation.
- `uv run ruff check examples bench`, all three examples, all four probes, YAML validation,
  and `uv run mkdocs build --strict` pass locally.

## Round 7 completed: sell outreach modeling

- Added the eight-stage sell outreach WorkflowSpec and canonical JSON fixture; Builder and JSON entry points produce the same SHA-256 hash.
- Added the fake-backed tool contract (`search_leads`, idempotent `save_lead`, `draft_outreach`, suppression check, approval-gated idempotent `send_email`) and replacement guidance in `integration/sell-outreach/INTEGRATION.md`.
- Added six acceptance tests plus journal-chain coverage: zero unconfirmed sends, suppression blocking, exact approved payload, crash recovery without resend, structured budget stop with saved leads retained, and audit reconstruction.
- Added `examples/07_sell_outreach.py`; it runs end-to-end with no API key.
- Verification: `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv run --extra dev pytest -x -q` → 39 passed; example output confirms one sent message and matching fixture.

## Next

Round 7 is complete. Commit and push `lane/examples-eng`.
