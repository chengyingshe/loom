# Core lane status

## Current task
C11–C13 implementation complete on `lane/core`; awaiting coordinator merge.

## Completed
- C02 package skeleton and public foundation exports.
- C03 validated shared types and structured errors.
- C04 typed event stream with monotonic sequence allocation.
- C05 dependency-injected RunContext.
- C06 narrow Model protocol and deterministic ScriptedModel (string, text, and tool-call scripts).
- C07 signature-derived Tool contract, side-effect and approval metadata.
- C08 explicit ToolRegistry allowlist.
- C09 three-state Policy and modes.
- C10 Budget and UsageLedger hard-limit enforcement.
- C11 MiddlewareStack four hooks with ordered before/after execution.
- C12 AgentLoop with model/tool turns, parallel tool barrier, policy/preflight checks, approval pause/resume, and structured result.
- C13 Agent/simple_agent, structured `DeferredToolRequests`, sync wrapper, and public exports from `loom` and `loom.core`.
- Foundation tests retained and passing.

## Verification
- Required command: `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q`
- Result: **4 passed in 0.20s** (pytest-asyncio emitted only a configuration deprecation warning).
- Increment committed and pushed: `3221f08` (`feat(core): add middleware agent loop and public API`).

## Blockers
- No cross-lane blockers. Coordinator should merge `lane/core` and run example integration after merge.

## Next
- Coordinator review/integration; add deeper contract tests if requested.
