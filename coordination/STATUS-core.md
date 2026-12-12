# Core lane status

## Current task
P1 Harness presets and middleware implemented on `lane/core`.

## Completed
- Added `loom.middleware` onion protocol with deterministic order, same-name replacement, and compatibility with existing core lifecycle hooks.
- Added official planning, virtual filesystem with traversal protection, reversible history offload/summarization, usage, keypool circuit-breaker/rotation, and tracing export middleware.
- Added `deep_agent`, `research_agent`, and `coding_agent` preset factories while preserving `simple_agent` API.
- Added model request metadata for transport credential injection.
- Added constrained `Agent.as_tool()` delegation with fresh child context/history, child budget, default read-only tools, and structured terminal results.
- Added `SubagentsMiddleware` and wired deep-agent subagent tools plus zero-key `examples/04_deep_agent_task.py`.

## Verification
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv run --extra dev pytest -x -q`: **32 passed** (existing pytest-asyncio deprecation warning only).
- Examples 1, 2, 3, and 4 all exit 0 (zero-key deterministic paths).

## Scope note
Only harness/middleware files, Example 4, status, plus the required small core compatibility changes (`ModelRequest.metadata` and middleware model-call wiring) were modified.
