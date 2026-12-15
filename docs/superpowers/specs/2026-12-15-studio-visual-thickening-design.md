# LOOM Studio visual thickening design

## Goal and boundaries

Complete the four task-book milestones in order on `lane/studio`: canvas editing, static Builder import, executable single-file export with the same canonical hash, and journal debugging. Keep all production changes inside `src/loom/studio` and `studio/web`; use tests and examples for evidence. Do not change workflow/core execution semantics, release files, tags, or other lanes.

## Architecture

The existing `WorkflowSpec` remains the interchange format and `spec_hash` remains the only hash authority. The React Flow canvas converts its presentation model to/from that format; layout is stored separately and never changes the spec hash. The thin FastAPI backend exposes static import, export, and run/replay data without executing imported source. The existing `Runner` supplies real journal events; the UI derives node status from those events rather than inventing execution state.

The single Studio page contains a node palette, graph canvas, selected-node form, import/export controls, and a run-debug panel. The eight requested palette types are `rule`, `llm`, `agent`, `gate`, `human`, `branch`, `parallel`, and `loop`; `skill` and `subworkflow` remain accepted imported/advanced types but are not added to the requested eight-type palette.

## Data flow and failure behavior

1. Editing updates React Flow nodes/edges and the derived `WorkflowSpec`; saving validates through the backend and persists spec/layout separately.
2. Import sends Python source to the AST importer. The backend returns the spec, report, node/edge counts, and warnings; opaque code is represented as a rule node with an explicit opaque marker. No import path executes user code.
3. Export serializes the same validated spec into a self-contained Python payload. The script prints the canonical hash and can run a deterministic rule-only workflow without credentials.
4. A real run returns journal events. Replay advances the event cursor and derives current/completed/failed/paused node state; human/gate pause events remain visible until resolved. Backend errors are displayed as actionable messages, not silently treated as success.

## Verification

Use Python 3.11 through the project environment. Run `uv run --python 3.11 --extra dev python -m pytest tests/studio tests/workflow/test_spec.py -q` for focused checks, then the full backend suite. Run `npm test` and `npm run build` in `studio/web`. Exercise a real example import, repeated saves, a config edit, export execution, and a real journal-producing run. Record exact commands, outputs, counts, hashes, and any unverified behavior in the final evidence report.
