# Concepts

## The weave

Warp threads are deterministic workflow structure; the weft is an agent run passing through it. LOOM keeps those two apart: structure is declared, validated, and hashed; intelligence is delegated to the model inside declared bounds.

## Core

The core loop is an async state machine with a typed event stream. Tools declare their contract explicitly — side effect (`read` / `write` / `external`), idempotency, replay safety, approval requirement, concurrency safety, timeout, call limits. Read-only tools may run in parallel; write tools act as barriers. Steering and follow-up queues let callers redirect a run between turns.

Non-determinism enters only through `RunContext`: clock, ID factory, random, model, tool I/O. That is what makes replay possible.

## Policy and approval

Every tool call passes a code-enforced Policy gate returning **Allow**, **Deny**, or **RequireApproval**, in `DEFAULT`, `EXPLORE` (no writes), or `DONT_ASK` (approval becomes denial) mode. Policies only tighten: a node-level policy can never loosen the global one. Approval payloads carry validated arguments, and approved arguments cannot be rewritten by hooks afterwards.

## Budget

Budgets are hard limits declared by the caller — steps, tool calls, tokens, cost, wall time, per-tool caps. Token/cost are pre-checked before a model call and settled after; parallel sub-budgets reserve against the parent ledger and cannot exceed it. Overruns return a structured `budget_exceeded` with usage so far, and the run can resume with a larger budget.

## Journal, checkpoint, replay

The journal is append-only and records tool intent before execution and outcome after. A write tool whose intent is recorded but outcome is unknown never reruns automatically after a crash — it goes to human confirmation unless declared idempotent. Checkpoints snapshot resumable state; replay re-executes from recorded nondeterministic events and must be byte-for-byte consistent; fork branches a new run from any checkpoint without mutating the original trajectory.

## WorkflowSpec IR

Workflows are data: a versioned, hash-addressed spec with ten node types (`rule`, `skill`, `llm`, `agent`, `gate`, `human`, `branch`, `parallel`, `loop`, `subworkflow`), typed state with reducers, a whitelisted condition-expression language, and 17 static validation rules. `parallel` is a join marker — topology expresses fan-out; multiple incoming edges default to OR, AND joins are explicit. Layout (canvas coordinates) is a separate document and never affects `spec_hash`.

The Builder API, the visual Studio canvas, and harness presets all produce this same spec, and code export round-trips back to the identical hash.

## Harness presets and extensions

Presets (`simple_agent`, `deep_agent`, `coding_agent`, `research_agent`) are assembly recipes over middleware — planning, filesystem working memory, constrained subagent delegation, context offloading — not separate runtimes. Extensions (MCP, Skills) load under three trust tiers; external tools default to approval-required, hash-pinned descriptions, and untrusted-output marking.
