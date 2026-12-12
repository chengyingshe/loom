# Core lane status

## Current task
Round 5 P0 exit hardening complete on `lane/core`.

## Completed
- Approval contract proves write tools execute zero times before approval, zero after rejection, and exactly once after approval; policy denial is checked before approval deferral.
- Budget reservations are checked before consuming step/tool quota, while model usage is settled from response metadata and produces structured stop reasons.
- Added deterministic 100-run replay contract coverage for scripted model/tool chains.
- Added `OpenAICompatibleModel` using standard-library `urllib`: configurable base URL, API key, model, injectable transport, request shape, tool-call JSON parsing, and usage mapping. Missing keys raise a clear error.
- No `.loom-checkpoints` files remain.

## Verification
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q`: **30 passed in 0.14s** (only the existing pytest-asyncio configuration deprecation warning).
- `PYTHONPATH=src uv run python examples/01_hello_agent.py`: exit 0.
- `PYTHONPATH=src uv run python examples/02_approval_agent.py`: exit 0; approval, rejection, and EXPLORE denial all reported with no EXPLORE tool execution.
- OpenAI adapter tests use injected fake transport only; no real API call or key is used.
