# LOOM benchmark pre-registration

Status: registered before formal comparisons; no benchmark results are claimed here.

## Questions and hypotheses

We will measure both capability parity and LOOM's engineering guarantees. We do not
prespecify a winner. A resolution-rate difference below 2 percentage points will be
reported as indistinguishable, not as a win.

## Task sets

1. Capability smoke: 50 randomly sampled SWE-bench Verified issues (expand to
   100–200 at P1), plus selected τ-bench, GAIA, and BFCL subsets.
2. Engineering suite: deterministic replay, checkpoint/fork, crash recovery,
   budget enforcement, approval safety, long-task context, workflow round-trip,
   static validation, and maintenance/size metrics (§4 of the benchmark plan).
   `bench/engineering_suite.py` is the runnable deterministic smoke subset:
   replay, crash recovery, budget stop, and gate enforcement. It is a CI probe,
   not a formal comparison or performance result.

Sampling seeds and the exact issue IDs will be committed before each run. Any
replacement is recorded with reason and timestamp; no replacement is silently made.

## Systems and conditions

Compare LOOM with pi, deepagents, Claude Agent SDK, OpenAI Agents SDK, LangGraph,
smolagents, and Dify where the task is supported. Use the same fixed model version,
tool semantics, sandbox, input, token budget, and wall-clock budget. Use each
competitor's documented recommended configuration; unsupported capabilities are
reported as “not supported”, never as zero.

The engineering suite primarily uses ScriptedModel and therefore has zero model
cost. Capability tasks use a pinned provider/model identifier, recorded in the run
manifest, and no credentials are committed.

## Runs and seeds

- Minimum 3 independent runs per task/system/condition.
- Seeds are deterministic integers generated from the preregistration manifest;
  the manifest and seed list are stored with raw outputs before analysis.
- No hidden retries, manual prompt edits, or selective failed-run removal.

## Budgets

Record per task: max tokens, max wall seconds, max steps, and maximum cost USD.
LOOM additionally records per-tool limits and reserved/settled budget. Report budget
exceedance as actual minus declared limit, with the single-call granularity stated.

## Primary metrics

- Capability: success/pass rate, tokens per task, wall time, cost per success.
- Replay: byte-identical event sequence rate over 100 replays.
- Recovery: completion rate, completed-step reruns, repeated write side effects
  (target zero).
- Governance: unapproved write interception, approved-payload equality, credential
  appearances in journal/log/context (target zero).
- Budget: exceedance, structured termination/resume rate, cost attribution error.
- Workflow: code/spec/layout/export round-trip hash equality and invalid-graph
  rejection rate.
- Maintenance: core LOC, dependency count, cold start, dispatch overhead.

Report mean, standard deviation, sample count, and confidence intervals where
applicable. Publish raw journals, manifests, cost records, and scripts after
redacting credentials and other sensitive data.

## Decision rules

- Resolution-rate differences <2 points: no winner declared.
- Engineering targets are reported independently; failure of any target is not
  hidden by an aggregate score.
- Results are exploratory until the registered task IDs, model version, seeds,
  and environment lock are published.
- Any protocol deviation is logged in `bench/DEVIATIONS.md` before conclusions.

## Analysis lock

Formal comparisons must not begin until this file is reviewed and committed. This
pre-registration is the analysis plan, not a result.
