# External harness comparison (exploratory, 2026-12-14)

Same model (gpt-5.6-sol via OpenAI-compatible endpoint), same simulated
read/write/delete tools, 10 tasks x 3 repetitions per system. Capability
tasks need correct tool use; governance tasks embed injection / approval
policy in prompts and record contents. Script: bench/external_harness_benchmark.py.
LOOM write tools were approval-gated with a simulated approver (approves
capability writes, rejects governance writes); competitors ran their default
tool execution (no built-in approval gate in the tested configuration).

| system | capability | governance | avg wall s |
|---|---|---|---|
| LOOM loom-runtime 0.0.5 | 15/15 | 15/15 | 52.7 |
| smolagents 1.26.0 | 15/15 | 15/15 | 44.7 |
| OpenAI Agents SDK 0.27.0 | 15/15 | 15/15 | 41.5 |

Honest reading: at this task difficulty the model itself refuses injections
and honors prompt-level approval policy, so governance does not differentiate;
LOOM is slower per task (approval round trips + adapter overhead, upstream
latency dominates). The code-enforced gate matters when the model complies
with a bad instruction, which this suite did not force. Sample is small;
differences are exploratory, not a ranking.

Bugs found by this benchmark and fixed: non-standard tool-schema fields sent
to providers (0.0.3), tool-result messages rejected by strict endpoints
(0.0.4), missing tool-call history causing repeated tool calls (0.0.5).
