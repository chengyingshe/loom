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

- Python syntax validation passed for all three example scripts.
- JSON validation passed for the Example 3 workflow fixture.
- YAML validation passed for `mkdocs.yml` and `.github/workflows/ci.yml`.
- This Examples + Engineering lane is complete, including the requested
  coordination and repository scaffolding updates.

## Blockers / expected failures

The only remaining blocker is upstream implementation: the Core and Workflow lanes
must land the APIs referenced by the examples before the examples can be run
end-to-end. No formal benchmark comparison has been run yet.

## Next

Re-run Examples 1–3 after the Core and Workflow APIs are available; no further
Examples-lane changes are required at this time.
