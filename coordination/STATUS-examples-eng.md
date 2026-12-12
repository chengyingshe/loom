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

## Blockers / expected failures

The Core and Workflow lanes have not yet implemented the APIs referenced by the
examples, so these scripts cannot currently execute. This is intentional per the
Examples-first task brief; API awkwardness is recorded in REQUESTS.md. No formal
benchmark comparison has been run.

## Next

Add CI/governance/docs scaffolding, validate YAML and Python syntax, then commit and
push each verified increment. Re-run examples after upstream lanes expose APIs.
