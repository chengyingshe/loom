# Core lane status

## Current task
P0 completeness audit and hardening on `lane/core`.

## Completed
- Added canonical AG-UI `RUN_*`/`STEP_*`/`TEXT_MESSAGE_*`/`TOOL_CALL_*` mapping with completeness coverage.
- Added CORE-5 hard per-tool and global wall-clock cancellation via `asyncio.wait_for`; timed-out tool coroutines are cancelled before structured stop.
- Added CORE-5 contract tests proving timed-out tool side effects do not complete or journal an outcome, slow model chains stop structurally, and a fresh loop resumes without replaying completed journal writes.
- Added CORE-4 exact external-tool approval evidence and monotonic deny-rule tightening coverage.
- Added CORE-3 stream/run views; CORE-4 exact validated-argument approval memory; CORE-5 budget presets; CORE-8 generic RunContext with artifact offload/readback, distillation, and untrusted markers.
- Added `coordination/P0-AUDIT.md`, a requirement-by-requirement CORE-1..9 and WF-1..9 audit with evidence tests and explicit partial/unsupported gaps.
- Added tool argument validation before policy/execution; invalid model calls are fed back as structured `ModelRetry` messages.
- Added typed agent/turn/message/tool event emission with monotonic sequence numbers while preserving the existing event compatibility view.
- Added focused P0 hardening tests for retryable invalid arguments and event stream completeness.
- Added terminal `ToolFailed` handling, per-tool `timeout_s`/`max_calls` contract fields, journal digest/fork primitives, and HMAC token primitives; retained partial audit status where enforcement evidence is incomplete.
- Added contract tests for structured `ToolFailed` termination, per-tool call-limit enforcement, independent journal forks with completed-write reuse, random-secret resume tokens, per-round prepare/terminal tool closure, exclusive scheduling, and valid/tampered/expired tokens.

## Verification
- `uv run pytest -q`: **122 passed** (one dependency deprecation warning).
- `uv run python examples/01_hello_agent.py`: **exit 0**.
- `uv run python examples/02_approval_agent.py`: **exit 0**.
- `uv run python examples/03_research_workflow.py`: not run in this round; prior verified **exit 0** with `json_matches_fixture: True`, expected paused human checkpoint.
- Plain `python3 examples/01..03` was also attempted but fails outside the project environment with `ModuleNotFoundError: loom`; `uv run python` is the authoritative project-environment run.

## Remaining P0 gaps
- Core live-rerun comparison and unfinished-write human confirmation matrix remain partial; prepare hooks, concurrency enforcement, signed/expiring resume tokens, and structured replan events are now covered.
- Workflow's full 17-check validator, strict dataflow/ValueRef/reducer/frame semantics, gate retry/timeout/cancellation, and budget allocation/aggregation remain partial.

## Scope note
This round modifies only `src/loom/core/`, `tests/core/`, and this status file, plus the previously committed audit table in `coordination/`.
