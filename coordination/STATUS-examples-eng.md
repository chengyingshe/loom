# Examples + Engineering Status

## Current task
- Implement `examples/05_mcp_and_skills.py` with a real newline-delimited MCP fixture, external approval/hash re-approval, SKILL.md loading, and sandbox execution.

## Completed
- Added `examples/mcp_fixture_server.py`, a zero-key protocol fixture.
- Added `examples/05_mcp_and_skills.py` executable demonstration.
- Added focused MCP/Skills tests covering discovery, invocation, hash change approval, and sandbox execution.

## Verification
- Example exits 0 and prints MCP result, `changed_requires_approval: True`, and sandbox output.
- Focused tests: 3 passed.
- Full suite currently has one pre-existing environment failure in `tests/extensions/test_registry_sandbox.py`: it invokes `python`, but this runner exposes only `python3`; all other 47 tests pass.

## Blockers
- None in implementation; full-suite environment issue noted above.
