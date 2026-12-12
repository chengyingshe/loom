# Examples + Engineering Status

## Current task
- LOOM Studio web canvas is complete in `studio/web/`; backend API contract remains unchanged.

## Completed
- Added Vite + React + React Flow Studio web app with registry-driven node palette, canvas editing, JSON properties panel, validation and spec save.
- Added lossless spec/layout ↔ React Flow conversion and Vitest coverage.
- Added `studio/web/README.md` with uvicorn and frontend dev/build instructions.
- Step 1 commit: `5b46a22` scaffold, conversion, tests.
- Step 2 commit: canvas, panel, README, build verification.

## Completed
- Added static WorkflowSpec Python export/import round-trip coverage in `tests/studio/test_importer.py`.
- Added `examples/06_studio_roundtrip.py`: imports Example3, edits an edge, exports and independently runs the script, then verifies the hash after re-import.
- Extended the Studio importer to recognize serialized WorkflowSpec exports without executing input code.

## Completed
- Added `integration/sell-outreach/sell_backend.py`, an environment-token HTTP adapter with injectable transport, safe errors, and idempotent approved send payloads.
- Added unit tests for request shape, bearer auth, missing token, error mapping, suppression re-check, and zero unapproved transport calls.
- Updated Sell integration contract with read-only probe result, production rollout/rollback, token scopes, and acceptance checklist.
- Added `examples/mcp_fixture_server.py`, a zero-key protocol fixture.
- Added `examples/05_mcp_and_skills.py` executable demonstration.
- Added focused MCP/Skills tests covering discovery, invocation, hash change approval, and sandbox execution.

## Verification
- Example exits 0 and prints MCP result, `changed_requires_approval: True`, and sandbox output.
- Focused tests: 3 passed.
- Full suite currently has one pre-existing environment failure in `tests/extensions/test_registry_sandbox.py`: it invokes `python`, but this runner exposes only `python3`; all other 47 tests pass.

## Blockers
- None in implementation; full-suite environment issue noted above.
