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

## Examples reinforcement (2026-12-13)
- Updated README and bilingual examples indexes to cover Examples 01–07 plus the `deep_research_agent` and `medical_assistant` demos.
- Marked P0, P1, and Studio status complete based on the checked-in deterministic examples and tests.
- Added `bench/deterministic_checks.py`: 25/25 approval payloads identical and 100/100 context offload readbacks exact.
- Appended the reproducible results to `bench/RESULTS.md`; deterministic validation now covers 50/50 gate scenarios and 20 fresh-process cold-import samples.
- Probed ddgs backends (`duckduckgo`, `brave`, `bing`), regions, and bounded timeouts. All providers were unavailable or timed out in this environment; the example now records that behavior through a narrow Wikipedia API fallback and uses a browser UA for the real-model path.
- The real-model deep-research sample was attempted with the environment-only key and browser UA but timed out before producing a report; no credential or partial output was retained.

## P0 加厚第四轮（2026-12-13）
- Builder now exposes all ten IR node declarations (`rule`, `skill`, `llm`, `agent`, `gate`, `human`, `branch`, `parallel`, `loop`, `subworkflow`) and `Workflow.from_spec()` preserves the IR losslessly by canonical hash.
- Added randomized IR↔Builder hash tests in `tests/workflow/test_builder_roundtrip.py`.
- Studio importer reports candidate/recognized node and edge counts with explicit recognition-rate properties. A 15-file generic Python corpus was reviewed: 15/15 files yielded at least one recognized node (100% file coverage); node/edge rates are reported per import and opaque code remains explicitly marked.
- Example 3 and Example 6 were run successfully from the repository environment. Fresh-wheel venv acceptance is deferred because this environment does not provide a `python` executable outside uv; the existing independent export execution and re-import hash check pass.
