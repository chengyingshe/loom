# Examples + Engineering Status

## Current task
- Sell outreach backend adapter and safety-first integration docs are complete; production switch and real sends remain explicitly gated on user confirmation.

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
