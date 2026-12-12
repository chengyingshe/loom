# Core lane status

## Current task
Round 4 core fixes complete on `lane/core`.

## Completed
- `ScriptedModel` now consumes exactly one queued response per `complete()` call; exhaustion returns an explicit `exhausted` event.
- `AgentLoop` converts budget and policy failures to structured `LoopResult` values with `stop_reason` and readable `output`.
- Approval resume executes approved tools and continues to text; rejection also continues to text.
- Added contract coverage for queue consumption, tool/text chains, approval decisions, EXPLORE denial, budget termination, tool execution, and middleware ordering.

## Queue semantics note
The approval example deliberately reuses one model instance across three agents. Under strict queue consumption, the first two model turns serve the approved path, the third queued response serves the rejected path, and the EXPLORE agent reaches explicit `model_exhausted` rather than replaying an old tool call. The example is unchanged as required; this behavior is locked by the queue contract and remains a meaningful structured terminal result.

## Verification
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q`: **16 passed in 0.11s** (pytest-asyncio emitted only its existing configuration deprecation warning).
- `PYTHONPATH=src uv run python examples/01_hello_agent.py`: exit 0; output:
  - `LOOM is replayable, gated, and budgeted.`
  - `input_tokens=0 output_tokens=0 cost=0.0`
- `PYTHONPATH=src uv run python examples/02_approval_agent.py`: exit 0; output:
  - `validated_args: {'path': 'notes.txt', 'body': 'hello'}`
  - `approved: The note was saved.`
  - `rejected: I will not write while EXPLORE mode is active.`
  - `explore: scripted model exhausted`

## Blockers
None.
