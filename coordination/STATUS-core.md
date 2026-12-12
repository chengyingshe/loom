# Core lane status

## Current task
P1 Harness presets and middleware implemented on `lane/core`.

## Completed
- Added `loom.middleware` onion protocol with deterministic order, same-name replacement, and compatibility with existing core lifecycle hooks.
- Added official planning, virtual filesystem with traversal protection, reversible history offload/summarization, usage, keypool circuit-breaker/rotation, and tracing export middleware.
- Added `deep_agent`, `research_agent`, and `coding_agent` preset factories while preserving `simple_agent` API.
- Added model request metadata for transport credential injection.

## Verification
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv run --extra dev pytest -x -q`: **32 passed** (existing pytest-asyncio deprecation warning only).
- Examples 1, 2, and 3 all exit 0.

## Scope note
Only harness/middleware files plus the required small core compatibility change (`ModelRequest.metadata`) were modified. Subagent API and Example 4 alignment remain follow-up work if the examples lane has not yet landed its contract.
