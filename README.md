# LOOM

<p align="center"><img src="docs/design/loom-icon.png" width="120" alt="LOOM logo"></p>

**LOOM is a minimal, extensible agent runtime that weaves agents into workflows: a tiny core loop, composable orchestration, ready-made harnesses, MCP/Skills extensions, and a visual studio — every run replayable, gated, and budgeted.**

LOOM 是一个极简可扩展的 Agent 运行时，像织机一样把 Agent 编织进工作流：极小核心 loop、可编排的确定性流程、开箱即用的 harness 预设、MCP/Skills 扩展与可视化 Studio，每一次运行都可重放、可门禁、有预算。

- **Replayable** — journal records every nondeterministic event; replay is byte-for-byte consistent, usable in CI and evals.
- **Gated** — code-enforced Policy (Allow / Deny / RequireApproval); what you approve is exactly what executes.
- **Budgeted** — hard limits on steps, tokens, cost, wall time and per-tool calls; overruns terminate structurally and can resume.

## Status

Early development (P0: Core + Workflow). Design documents live in [`docs/design/`](docs/design/):
[PRD](docs/design/loom-prd-20261212.md) ·
[Complete design](docs/design/loom-complete-design-20261212.md) ·
[WorkflowSpec IR](docs/design/loom-workflow-ir-design-20261212.md) ·
[Benchmark plan](docs/design/loom-benchmark-plan-20261212.md) ·
[Development plan](docs/design/loom-dev-plan-20261212.md)

Package name on PyPI: `loomai` (`import loom`). Python >= 3.11.

## License

Apache-2.0
