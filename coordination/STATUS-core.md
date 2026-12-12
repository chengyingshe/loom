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
`pytest -x -q` (pending run before commit).

## Blockers
C11–C13 (middleware, loop, Agent API) remain; no cross-lane blockers.

## Next
Run tests, commit/push this increment, then implement middleware and loop contracts.
