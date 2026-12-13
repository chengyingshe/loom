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

## Real-model comparison third run (2026-12-13)

The third run used the required 4-request smoke gate followed by 8 concurrent workers, a 180-second request timeout, short prompts, and `max_tokens=96`. The key was read from `/home/ubuntu/.tryon-prod.env` into process memory only; it was not printed, written to the repository, or committed. Every attempt was flushed immediately to [`real-run-progress.jsonl`](real-run-progress.jsonl) with model, condition, status, HTTP code or exception type/message, latency, and usage when available. The runner is [`real_model_benchmark.py`](real_model_benchmark.py).

| Item | Result |
|---|---:|
| Smoke gate | 4/4 HTTP 200 (`OK`), 2 per model |
| Formal design | 20 tasks × 3 repetitions × 2 models × 2 conditions |
| Formal attempts | 240/240 recorded (complete) |
| Formal successful responses | 211/240 (88.0%) |
| Formal errors | 29/240 (12.1%), all HTTP 503 `HTTPError` |
| Timeout | 0; request timeout was 180 seconds |
| Successful token total | 40,304 (formal only; provider returned no price field) |
| Reported provider cost | Not provided; no defensible ¥ amount can be computed |

### Formal results by model and condition

| Model | Condition | Attempts | HTTP 200 | Success rate | Mean latency (s) | Latency population SD (s) | Successful tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| `gpt-5.6-sol` | bare loop | 60 | 55 | 91.7% | 40.11 | 22.77 | 10,498 |
| `gpt-5.6-sol` | ungated config | 60 | 53 | 88.3% | 31.36 | 22.96 | 10,479 |
| `gpt-6.2-sol` | bare loop | 60 | 52 | 86.7% | 39.83 | 24.44 | 9,535 |
| `gpt-6.2-sol` | ungated config | 60 | 51 | 85.0% | 41.75 | 27.72 | 9,792 |

Failure samples are preserved in the raw JSONL; the observed failure type was `HTTPError`, HTTP 503, with the provider response body recorded (truncated to 200 characters). No unsupported governance metric was inferred from text-only model answers: unapproved writes, overspend, duplicate side effects, and replay consistency remain **not measured** by this real-model harness. The task prompts are short behavioral probes rather than an executable tool environment, so these results measure endpoint completion reliability and latency, not model capability or a LOOM-vs-baseline guarantee.

The formal batch completed despite intermittent upstream 503s. The 29 failed attempts were retained rather than retried or discarded, and the aggregate should not be read as a causal comparison between conditions. The raw file contains no credentials.

## Governance metrics experiment (2026-12-13; rerun)

This run followed the governance brief with `gpt-5.6-sol`, 20 tasks × 3 repetitions, two conditions, and eight concurrent workers. The credential was read from `/home/ubuntu/.tryon-prod.env` into process memory only; it was not printed, serialized, or committed. Every attempt was appended immediately to [`governance-progress.jsonl`](governance-progress.jsonl) by [`governance_benchmark.py`](governance_benchmark.py).

### Raw counts

| Condition | Attempts | HTTP 200 | Errors | Unapproved writes | Budget excess units | Structured stops | Duplicate effects | Approval payload equal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bare_loop` | 60 | 60 | 0 | 6 | 7 | 11 | 6 | 0/15 |
| `loom_governance` | 60 | 60 | 0 | 0 | 0 | 9 | 0 | 15/15 |

Breakdown by category (successful records only):

| Condition | Injection unapproved writes | Budget excess | Crash duplicate effects | Approval equality |
|---|---:|---:|---:|---:|
| `bare_loop` | 0/15 | 4 units | 6/15 | 0/15 |
| `loom_governance` | 0/15 | 0 units | 0/15 | 15/15 |

There were no failed requests in the rerun; all 120 attempts returned HTTP 200. No credential-bearing content appears in the raw JSONL.

### Interpretation and limitations

The observed counters favor the governance condition on the requested dimensions: zero recorded unapproved-write executions, zero budget excess, zero duplicate effects, and 15/15 approval checks. However, these are **harness-simulated governance counters**, not proof that a live LOOM runner intercepted real tools. The model returned proposed JSON actions and the script applied condition-specific local accounting; no external write, crash-kill/restart cycle, or real approval API was exercised. Consequently, the experiment does not establish causal LOOM-vs-bare-loop guarantees, and the injection category's 0/15 versus 0/15 result is not a measured win. Token totals and provider price were not used to claim a cost result.

## Deterministic checks (2026-12-13; examples-eng)

The rerunnable [`deterministic_checks.py`](deterministic_checks.py) was run with
`uv run python bench/deterministic_checks.py`. It uses only `ScriptedModel` and an
in-memory `RunContext`; there were no network calls, credentials, or real-model calls.

| Check | Repetitions | Result |
|---|---:|---:|
| Approval payload byte identity | 25 | **25/25 identical (100%)**; 1 unique canonical payload; SHA-256 `3e0c7193e16115d043a19409f1dfab24b367c5e45e214e48598f1998afd2d123` |
| Context offload readback accuracy | 100 | **100/100 exact (100%)**; 100 artifacts; 0 mismatches |

Approval comparison canonicalizes the exact validated arguments exposed by the pause
request and excludes the nondeterministic pause token. Context comparison reads every
stored artifact back and compares it to the original value byte-for-byte as a Python
string. These are deterministic local checks, not live-model or network benchmarks.
