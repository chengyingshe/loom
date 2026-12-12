# Core lane status

## Current task
Implementing Core C02–C13 contracts on `lane/core`.

## Completed
- C02 package skeleton and public foundation exports.
- C03 validated shared types and structured errors.
- C04 typed event stream with monotonic sequence allocation.
- C05 dependency-injected RunContext.
- C06 narrow Model protocol and deterministic ScriptedModel.
- C07 signature-derived Tool contract.
- C08 explicit ToolRegistry allowlist.
- C09 initial three-state Policy and modes.
- C10 Budget and UsageLedger hard-limit enforcement.
- Added real pytest coverage for foundation contracts.

## Verification
- `uv run pytest -x -q` initially failed during collection because the environment resolved Python 3.10 while `StrEnum` requires 3.11; fixed PolicyMode to use portable `str, Enum`.
- `PYTHONPATH=src pytest -x -q`: **4 passed** (Python 3.10 system pytest; pytest-asyncio emitted only a configuration deprecation warning).

## Blockers
C11–C13 (middleware, loop, Agent API) remain; no cross-lane blockers.

## Next
Run tests, commit/push this increment, then implement middleware and loop contracts.
