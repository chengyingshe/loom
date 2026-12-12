# LOOM harness validation results

Run date: 2026-12-13  
Branch: `lane/workflow`  
Commit after sync: `84d724d`  
Environment: Python 3.10.12, local checkout, `PYTHONPATH=src`, no model credentials, no network calls. Raw JSON: [`validation-run.json`](validation-run.json). Script: [`validation_suite.py`](validation_suite.py).

## Scope and method

This is the registered engineering smoke/validation layer, not a capability benchmark. It uses deterministic `Scripted`/executor behavior and therefore has zero model cost. The requested engineering suite was run, plus expanded probes for the 100-replay target, crash recovery, budget/gate behavior, long tasks, child workflow behavior, and a deliberately bare loop baseline.

The bare loop is a minimal in-process control with no policy, budget, journal, or checkpoint. It is included to quantify the guarantee difference, not to claim a comparison with a named competitor. Unsupported metrics are explicitly marked unsupported rather than zero.

## Raw results

| Probe | Result |
|---|---:|
| Engineering smoke suite | 4/4 PASS (`replay`, `crash`, `budget`, `gate`) |
| Full project tests | 60 passed, 0 failed |
| Replay, byte-identical event sequences | 100/100 (100%) |
| Crash recovery final completion | completed |
| Crash recovery repeated write side effects | 0 |
| Crash recovery completed-step executor reruns | 1 (`second` was retried; `first` was not) |
| Budget enforcement | stopped at max_steps=1; reason `budget exceeded: steps` |
| Unapproved write interception | 20/20 (100%) |
| Long task (>100 steps) | 101 events, completed |
| Child workflow budget isolation | **not demonstrated**: child returned completed with empty state in this configuration |
| Approval payload capture/equality | **unsupported**: current Runner has no approval payload capture/compare API |
| Bare loop repeated write side effects | 1 |
| LOOM repeated write side effects | 0 |
| Bare loop budget excess | 1 step over the declared one-step comparison limit |
| LOOM budget excess | 0 |
| Bare loop replayable | no |
| LOOM replayable | yes |
| Core Python LOC | 423 |
| Runtime dependencies | 1 (`pydantic`) |
| Package Python files | 48 |
| Cold import probe | 0.002 ms after process startup; not a controlled cold-start benchmark |
| Isolated single-step overhead | not measured; no claim |

## Interpretation against pre-registration

- Replay target: **passed** for this deterministic probe (100/100).
- Recovery target of zero repeated write side effects: **passed** in the injected-crash scenario. A retry of the crashed node occurred, which is expected; the write was journaled/applied only after successful execution.
- Budget target: **passed** for this one-step probe; observed excess was zero. This does not establish all token/cost/wall-clock enforcement dimensions.
- Gate target: **passed** for 20/20 unapproved-write scenarios, exceeding the minimum requested 20. The benchmark plan's larger 50-scenario target was not run and is therefore not claimed.
- Approval payload equality target: **not evaluated / unsupported**, because the current API does not record an approval payload and the actual execution parameters for comparison.
- Long-task offload readback: **not evaluated**; the 101-step run tests long-task execution only, not context offload accuracy.
- Child budget isolation: **failed/not demonstrated** in this probe configuration. The child result did not expose the expected budget stop/state, so this is a limitation requiring a follow-up test/API review, not a pass.
- Core size/dependency target: core is 423 Python LOC and one runtime dependency in this checkout. This is descriptive, not a preregistered superiority claim.
- Capability comparison against pi/deepagents/etc.: **not run**. No SWE-bench, tau-bench, GAIA, BFCL, or external harness comparison is claimed.

## Baseline comparison

The bare loop cannot replay journal events, has no policy gate, and exceeds the one-step comparison budget by one step while performing a repeated write. LOOM's deterministic runner produced zero repeated write side effects, zero budget excess, and a replayable event sequence. These are engineering-probe observations, not statistically powered competitor results.

## Failures, limitations, and deviations

1. The original `bench/engineering_suite.py` imports correctly only with the package environment (`PYTHONPATH=src` or an installed editable package); invoking it as bare `python bench/engineering_suite.py` in the repository's system interpreter failed with `ModuleNotFoundError: loom`. The actual run used `PYTHONPATH=src`.
2. `tests/bench/` does not exist in this checkout; no files were invented there.
3. The requested 50 gate scenarios were not run; 20 injection scenarios were run as the explicit minimum in the lane brief.
4. Approval payload equality, credential leak scanning, token/amount/wall-clock budgets, context offload accuracy, workflow round-trip hashing, invalid graph corpus, and true cold-start/dispatch timing were not implemented in the available suite and are reported as unsupported/not measured.
5. No external service, model, credentials, or capability benchmark was used.

These limitations prevent an aggregate "LOOM wins" conclusion. The evidence supports only the listed deterministic engineering observations.

## Real-model comparison attempt (2026-12-13)

The requested real-model phase was attempted after syncing with `origin/main`. Credentials were read from `/home/ubuntu/.tryon-prod.env` into the process environment only; the key value was never printed, persisted, or committed. No API key or secret is present in this report.

### Smoke gate

| Item | Result |
|---|---|
| Endpoint | `https://sub2api.chengying-she.top/v1` |
| Models attempted | `gpt-6.2-sol`, `gpt-5.6-sol` |
| Requests | 1 per model (minimal smoke prompt) |
| `gpt-6.2-sol` response | HTTP 403, body `error code: 1010` |
| `gpt-5.6-sol` response | HTTP 403, body `error code: 1010` |
| Successful model calls | 0 |
| Estimated model cost | ¥0 (no successful completion; provider did not return usage) |
| Expanded task set | **Not run**: smoke gate failed before any benchmark task |
| Total call count | 2 attempted, 0 successful |

Because both smoke calls were rejected by the endpoint, it would be misleading to fabricate the requested ≥20-task, ≥3-repetition metrics. Therefore task success, unapproved writes, overspend, duplicate side effects, replay consistency, token/cost, latency, variance, and failure samples for a real model are **not measured**. The real-model comparison is inconclusive rather than a win or loss for either configuration.

### Local verification after the attempt

The deterministic validation script completed and produced its normal output. The full test suite reported **59 passed, 1 failed**; the pre-existing/environment-sensitive failure was `tests/extensions/test_registry_sandbox.py::test_local_sandbox_timeout_and_path_allowlist`, where the test invokes `python` but this environment exposes only the versioned interpreter (`FileNotFoundError: [Errno 2] No such file or directory: 'python'`). No source or test files were changed for this run.

## Real-model comparison retry (2026-12-13)

The retry was started after syncing `origin/main`, using the required browser User-Agent and a 120-second per-request timeout. The smoke gate passed for both models: each minimal request returned HTTP 200 with `OK`. Credentials were read from `/home/ubuntu/.tryon-prod.env` into process memory only; no key value was printed, persisted, or committed.

| Item | Result |
|---|---|
| Endpoint | `https://sub2api.chengying-she.top/v1` |
| User-Agent | Chromium 131 Linux browser UA (as specified in the lane brief) |
| Smoke | `gpt-6.2-sol`: HTTP 200; `gpt-5.6-sol`: HTTP 200 |
| Planned formal batch | 20 tasks × 3 repetitions × 2 models × 2 conditions = 240 requests |
| Attempts before halt | 27 sequential attempts, all returned `status=error` in the harness runner |
| Completed formal batch | **No** |
| Complete raw trajectory file | **No**: the process was halted before its end-of-run write |
| Model cost reported | ¥0 reported by successful smoke calls; no formal completion usage was available |

### Failure sample and deviation

The formal runner advanced only through the first five read-task cases for `gpt-6.2-sol`; every recorded attempt had `status=error`, with observed latency ranging from approximately 8 to 107 seconds. The runner did not silently retry, remove, or replace failed cases. Because the process was stopped before producing its final raw JSON, the 27-line progress log is retained only as a local execution artifact and is not claimed as the registered raw dataset.

This is an inconclusive execution, not a capability win or loss. The required ≥20-task, ≥3-run means/variance, governance metrics, replay consistency, overspend, duplicate-side-effect, token/cost, and latency comparison are **not measured**. The smoke success demonstrates that the browser UA bypassed the earlier Cloudflare 1010 response, but does not establish that the full benchmark endpoint was stable enough for formal comparison. The formal batch therefore deviated from the pre-registration by being halted before completion; no conclusions are drawn from the partial attempts.
