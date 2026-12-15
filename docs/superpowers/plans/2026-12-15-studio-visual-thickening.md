# LOOM Studio visual thickening implementation plan

> **For AI workers:** Use `subagent-driven-development` or `executing-plans` to implement this plan. Check each task after its tests pass.

**Goal:** Deliver the four Studio milestones on `lane/studio` with reproducible hash/import/export/journal evidence.

**Architecture:** Keep `WorkflowSpec` and `spec_hash` as the contract. Extend the thin Studio API and React Flow UI only; use the existing static importer and Runner. Store layout separately from canonical spec data.

**Stack:** Python 3.11, Pydantic/FastAPI/pytest; React 18, React Flow 12, TypeScript/Vitest/Vite.

---

### Task 1: Canvas editing and stable persistence

**Files:** `studio/web/src/converter.ts`, `studio/web/src/App.tsx`, `studio/web/src/style.css`, `studio/web/tests/converter.test.ts`, `src/loom/studio/server/app.py`, `tests/studio/test_server.py`.

- [ ] Add tests for all eight palette types, edge/parameter round trips, repeated save hash equality, and hash change after a config edit.
- [ ] Run the focused frontend and backend tests and confirm the new assertions fail for missing behavior.
- [ ] Implement controlled node creation, connection, selection, parameter editing, save/load, and backend validation/persistence without changing core models.
- [ ] Run `npm test`, `npm run build`, and `uv run --python 3.11 --extra dev python -m pytest tests/studio tests/workflow/test_spec.py -q`.
- [ ] Commit and push milestone 1 to `lane/studio`.

### Task 2: Static Builder import and rendering

**Files:** `src/loom/studio/server/app.py`, `src/loom/studio/importer.py` only if an importer bug is demonstrated, `studio/web/src/App.tsx`, `tests/studio/test_importer.py`, `tests/studio/test_server.py`, `studio/web/tests/converter.test.ts`.

- [ ] Add a failing API/UI contract test for importing a real example and preserving its report and opaque marker.
- [ ] Implement a source-import endpoint that calls the existing AST importer without executing source; render returned nodes/edges and warnings.
- [ ] Verify `examples/03_research_workflow.py` through the API/importer and record actual node and edge counts.
- [ ] Run focused tests plus frontend build; commit and push milestone 2.

### Task 3: Single-file export with matching hash and execution

**Files:** `src/loom/studio/server/app.py`, `studio/web/src/App.tsx`, `tests/studio/test_server.py`, `examples/06_studio_roundtrip.py` or a Studio-specific evidence test.

- [ ] Add a failing test that exports a saved rule-only spec, parses the script, compares its canonical hash to the saved JSON, and executes it in a subprocess.
- [ ] Implement export using the existing canonical serialization; include hash output and a deterministic execution path that needs no model key.
- [ ] Run the exported script and the round-trip evidence command; capture stdout and exit status.
- [ ] Run focused backend tests and frontend build; commit and push milestone 3.

### Task 4: Journal replay and pause visualization

**Files:** `src/loom/studio/server/app.py`, `studio/web/src/App.tsx`, `studio/web/src/converter.ts`, `studio/web/tests/converter.test.ts`, `tests/studio/test_server.py`.

- [ ] Add failing tests for replaying actual Runner events, deriving node states, and exposing human/gate pause information.
- [ ] Implement run/replay API data and a UI timeline with current/completed/failed/paused states and an explicit approval panel.
- [ ] Produce a real run journal through the backend, replay it, and verify the UI state derivation against the returned events; do not substitute fabricated events for the primary evidence.
- [ ] Run the full backend suite, frontend tests/build, review the final diff against `origin/main`, and commit/push milestone 4.

### Final evidence

- [ ] Record `git rev-parse HEAD`, `git diff --stat origin/main`, exact test/build commands and outputs, import counts, repeated-save/config-edit hashes, exported script stdout, journal run/replay evidence, and local startup commands/ports.
- [ ] State every known gap explicitly and leave merging to the mainline owner.
