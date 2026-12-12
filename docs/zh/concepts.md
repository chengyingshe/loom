# 核心概念

## 编织模型

经线是确定性的 workflow 结构，纬线是穿行其中的 Agent 运行。LOOM 把两者分开：结构被声明、校验、哈希；智能在声明的边界内交给模型。

## Core

核心 loop 是 async 状态机，带类型化事件流。工具显式声明契约——副作用（`read` / `write` / `external`）、幂等、重放安全、是否需审批、并发安全、超时、调用上限。只读工具可并行，写工具形成屏障。steering 与 follow-up 队列让调用方能在 turn 之间改道。

非确定性只能经 `RunContext` 注入：时钟、ID、随机、模型、工具 I/O。这是可重放的前提。

## Policy 与审批

每次工具调用都过代码层 Policy 门禁，返回 **Allow**、**Deny** 或 **RequireApproval**，模式有 `DEFAULT`、`EXPLORE`（禁写）、`DONT_ASK`（审批转拒绝）。Policy 只能收紧：节点级 policy 永不能放宽全局 policy。审批载荷携带已校验参数，批准后参数不可被 hook 改写。

## Budget

预算是调用方声明的硬上限——步数、工具调用、token、费用、墙钟、单工具上限。token/费用在模型调用前预检、调用后结算；并行子预算向父账本预留，不能突破父预算。超限返回结构化 `budget_exceeded`（含已用量），加大预算即可续跑。

## Journal、Checkpoint、Replay

journal 是 append-only：工具执行前记 intent、执行后记 outcome。intent 已记而 outcome 未知的写工具，崩溃后绝不自动重跑——除非声明幂等，否则转人工确认。checkpoint 保存可恢复状态；replay 用记录的非确定性事件重演，必须逐字节一致；fork 从任意 checkpoint 分叉新运行，不改原轨迹。

## WorkflowSpec IR

工作流是数据：带版本、hash 寻址的 spec，十种节点（`rule`、`skill`、`llm`、`agent`、`gate`、`human`、`branch`、`parallel`、`loop`、`subworkflow`）、带 reducer 的类型化状态、白名单条件表达式语言、17 条静态校验。`parallel` 是汇聚标记——拓扑表达扇出；多入边默认 OR，AND 汇聚必须显式。布局（画布坐标）是独立文档，永不影响 `spec_hash`。

Builder API、可视化 Studio 画布、harness 预设产出同一份 spec，代码导出往返 hash 不变。

## Harness 预设与扩展

预设（`simple_agent`、`deep_agent`、`coding_agent`、`research_agent`）是 middleware 之上的组装配方——规划、文件系统工作记忆、受约束的子 agent 委派、上下文卸载——不是独立运行时。扩展（MCP、Skills）按三级信任加载；外部工具默认需审批、描述 hash 锁定、输出标记不可信。
