# LOOM budget semantics (M0)

## Five dimensions

A run has hard limits for: `steps`, `tokens` (input + output), `cost` (USD),
`wall_s`, and `per_tool` call count. A tool may also declare a per-call timeout;
that timeout is execution containment rather than a sixth aggregate dimension.
Unset dimensions are unbounded.

## Accounting points

- Reserve one step immediately before a model turn or tool dispatch.
- For a named tool, reserve its call count at the same point.
- A rejected reservation is not usage and no side effect may begin.
- Settle input/output tokens and cost from the completed model response.
- Check wall time before dispatch and at normal control boundaries.
- Tool timeout is enforced around the invocation, not inferred after return.
- Workflow child envelopes are reserved before child execution; actual child
  usage rolls up and unused reservation is released.

## Hard stop

Exhaustion produces a structured budget stop and no further model or tool work
is dispatched. Step and per-tool limits stop before starting work at the limit.
Tokens and cost are known only after a response, so the in-flight response may
settle over limit; execution then stops immediately. Wall-time and tool timeout
are best-effort cancellation boundaries and must not report a completed side
effect as timed out.

The core Python `UsageLedger` exposes all five dimensions. Workflow
`BudgetLedger` currently models steps/tokens/cost/wall and a per-tool mapping,
with reservation/settlement semantics.
