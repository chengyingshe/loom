# LOOM

**LOOM is a minimal, extensible agent runtime that weaves agents into workflows.**

Like a loom weaving weft through warp, LOOM weaves agent runs through deterministic workflow structure: a tiny core loop, composable orchestration, ready-made harness presets, MCP/Skills extensions, and a visual studio. Every run is **replayable, gated, and budgeted**.

## Why it exists

The hard part of production agents is not one model call, but everything around it: long-running execution that survives crashes, write operations that must not run unapproved, token budgets that must not silently blow up, and trajectories you can replay in CI when something goes wrong. Most frameworks optimize for demos; LOOM optimizes for those engineering guarantees, with a core small enough to read in an afternoon.

## Design principles

- **Replayable** — the journal records every nondeterministic event; replay is byte-for-byte consistent.
- **Gated** — code-enforced Policy (Allow / Deny / RequireApproval); what you approve is exactly what executes.
- **Budgeted** — hard, caller-declared limits; overruns terminate structurally and can resume.
- **Minimal core, layered growth** — Core stays under 3,000 lines with one runtime dependency (Pydantic).
- **One IR, three entrances** — Builder code, visual canvas, and presets produce the same WorkflowSpec.

## Status

Early development (P0: Core + Workflow). Start with the [Quickstart](quickstart.md), then read [Concepts](concepts.md). Design documents (Chinese) live in the repository under `docs/design/`.
