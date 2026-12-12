# Core lane status

## Current task
Studio AST importer implemented on `lane/core` (ST-00 item 1 only).

## Completed
- Added `loom.studio.importer`: static Python AST importer that never imports or executes user code.
- Recognizes LOOM Builder workflow/state/node/edge declarations, common tool/agent/LLM calls, conditionals, and loops.
- Unknown code degrades to explicitly marked opaque `rule` nodes with source and import-report warnings.
- Added import report findings, recognized items, opaque nodes, confirmation prompts, file helper, and `python -m loom.studio.importer` CLI.
- Added `tests/studio/test_importer.py` covering Builder recovery, common patterns, opaque fallback, and syntax errors.

## Verification
- `uv run pytest tests/studio -q`: **4 passed** (pytest-asyncio deprecation warning only).
- `uv run pytest -q`: **60 passed** (pytest-asyncio deprecation warning only).

## Scope note
This round modifies only `src/loom/studio/`, `tests/studio/`, and this status file. Export, server, web, and example work remain intentionally untouched.
