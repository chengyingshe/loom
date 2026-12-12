# LOOM

**LOOM 是一个极简可扩展的 Agent 运行时，像织机一样把 Agent 编织进工作流。**

经线是确定性的 workflow 结构，纬线是 Agent 运行：极小核心 loop、可编排的确定性流程、开箱即用的 harness 预设、MCP/Skills 扩展与可视化 Studio。每一次运行都**可重放、可门禁、有预算**。

## 为什么做它

生产级 Agent 的难点不在一次模型调用，而在它周围的一切：长任务崩溃后能恢复、写操作未经批准绝不执行、token 预算不能悄悄爆掉、出问题时轨迹能在 CI 里重放。多数框架为 demo 优化，LOOM 为这些工程保证优化，同时核心小到一个下午能读完。

## 设计原则

- **可重放**：journal 记录全部非确定性事件，重放逐字节一致。
- **可门禁**：代码层 Policy（Allow / Deny / RequireApproval），批准的正是将要执行的。
- **有预算**：调用方声明的硬上限，超限结构化终止且可续跑。
- **极小核心、分层生长**：Core 控制在 3000 行内，运行时仅依赖 Pydantic。
- **一个 IR、三个入口**：Builder 代码、可视化画布、预设产出同一份 WorkflowSpec。

## 状态

早期开发（P0：Core + Workflow）。从[快速开始](quickstart.md)入手，再读[核心概念](concepts.md)。设计文档在仓库 `docs/design/` 下。
