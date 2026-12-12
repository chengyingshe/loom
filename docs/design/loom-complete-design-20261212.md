# LOOM 完整 Agent 系统设计方案

日期：2026-12-12。状态：设计定版稿，未开始编码。
项目：**LOOM**（Loop Orchestration & Operations Management），包名 `loomai`，`import loom`，仓库拟 `chengyingshe/loom`。
配套文档：框架总设计 `agent-framework-design-20261212.md`、WorkflowSpec IR 详设 `loom-workflow-ir-design-20261212.md`、深度调研与源码对照报告同目录。
LOGO 定版：三根深蓝经线 + 一根珊瑚红纬线上下穿梭（`loom-logo-final.png` / `loom-icon.png` / `loom-logo-final.svg`）。

> LOOM is a minimal, extensible agent runtime that weaves agents into workflows: a tiny core loop, composable orchestration, ready-made harnesses, MCP/Skills extensions, and a visual studio — every run replayable, gated, and budgeted.
>
> LOOM 是一个极简可扩展的 Agent 运行时，像织机一样把 Agent 编织进工作流：极小核心 loop、可编排的确定性流程、开箱即用的 harness 预设、MCP/Skills 扩展与可视化 Studio，每一次运行都可重放、可门禁、有预算。

---

## 1. 定位与差异化

不做又一个 LangChain/CrewAI 式通用框架。LOOM 的定位是**确定性、可重放、可门禁的 Agent 运行时内核**：智能归模型，工程保证归框架。

对标结论（2026-12-12 多 Agent 并行深研 + 源码对照）：
- 骨架学 **pi**：极小 core、扩展面、append-only 轨迹树、双队列、工具并行屏障。
- 能力清单学 **deepagents**：规划、文件工作记忆、子 agent、上下文 offload、审批三态；不学它的三层栈与 LangSmith 耦合。
- 编排学 **LangGraph 的语义**（checkpoint/中断/分叉），不背它的 channel/super-step 机器（约 30k 行）。
- 画布学 **Dify 的暂停恢复语义**，不做平台锁定：画布只是 IR 的编辑器。
- 保留自有存量优势：catalog 白名单、硬预算、KeyPool 熔断限流、SSE 白名单、受控配置覆盖（只能收紧不能放宽）。

三条招牌保证（竞品普遍缺失）：
1. **可重放**：journal 记录全部非确定事件，replay 逐字节一致，eval/CI 可断言轨迹。
2. **可门禁**：Policy 代码执法三态（Allow/Deny/RequireApproval），审批所见即所批（validated_args 快照）。
3. **有预算**：步数/token/金额/墙钟/per-tool 硬上限，调用方声明，超限结构化终止可续跑。

## 2. 系统分层

```
┌──────────────────────────────────────────────────────────────┐
│ Studio（可选 Web 应用）                                        │
│ 已有代码 AST 导入可视化 / 拖拽编排 / 导出 Python 脚本           │
│ 运行调试 / 轨迹时间线 / 审批收件箱                              │
├──────────────────────────────────────────────────────────────┤
│ Presets / Harness（官方预设）                                  │
│ simple_agent / deep_agent / coding_agent / research_agent     │
│ = Core + middleware 栈 + 工具集的装配配方，不是新运行时          │
├──────────────────────────────────────────────────────────────┤
│ Extensions（扩展层）                                           │
│ MCP client/server · Skills(SKILL.md) · 工具包 · 节点类型        │
│ 三级信任：builtin / catalog 白名单 / external(hash 锁定+审批)    │
├──────────────────────────────────────────────────────────────┤
│ Workflow（编排层）                                             │
│ WorkflowSpec IR + Builder API + 确定性 Runner                  │
│ 10 种节点 / 条件表达式 / 静态校验 / checkpoint / 暂停恢复        │
├──────────────────────────────────────────────────────────────┤
│ Core（极简内核，目标 <3000 行，仅依赖 pydantic）                 │
│ Agent loop · Tool 契约 · Event 流 · Policy · Budget            │
│ Trajectory/Journal · Checkpoint 接口 · Model 窄协议             │
└──────────────────────────────────────────────────────────────┘
        导出：MCP server / AG-UI 事件 / OpenTelemetry
```

包结构（monorepo，独立发版）：`loomai`（core，含 workflow 子包先行）→ 稳定后拆 `loomai-harness`、`loomai-ext-mcp`、`loomai-ext-skills`、`loomai-studio`；contrib 放 postgres checkpoint、沙箱、A2A/AG-UI 适配。

上手三档，同一心智模型：只要 agent 十行跑起来 → 要编排加 workflow → 要长任务换预设 harness。

## 3. Core 内核

七件套：

1. **Agent loop**：async 状态机，sync 包装；双队列（steering 中途注入 / follow-up 续跑）；工具屏障并行（read_only 并行、写工具屏障）；末轮收口为 prepare 策略。
2. **Tool 契约**：`@tool(side_effect, idempotent, replay, requires_approval, concurrency_safe, timeout_s, max_calls)`；参数 schema 从签名推导或显式 Pydantic；校验失败 ModelRetry 回喂，终局失败 ToolFailed；大结果落 artifact 只回引用。
3. **Event 流**：四级 typed 事件（agent/turn/message/tool）带 seq；stream 是本体，run 是消费到终态的包装；对外映射 AG-UI。
4. **Policy 门禁**：`check(ctx, action) -> Allow | Deny | RequireApproval`；模式 DEFAULT/EXPLORE 只读/DONT_ASK 无人值守转拒绝；规则只能收紧；批准沉淀建议规则治审批疲劳；参数校验后不可被钩子改写。
5. **Budget 硬约束**：步数/token/金额/墙钟/per-tool；预设 chat/task/workflow_node；超限带 stop_reason 结构化终止、可续跑。
6. **Trajectory/Journal**：append-only journal 带 seq；轨迹 JSONL 树可分支；工具 intent/outcome 记录，崩溃后未完成写工具不自动重跑转人工；replay/fork/live-rerun 三种重放。
7. **Model 窄协议**：`complete(req) -> AsyncIterator[ModelEvent]`；内置 OpenAICompatible + FakeModel/ScriptedModel；KeyPool 熔断/限流为官方 middleware 不进 core。

上下文与依赖：`Agent[Deps, Output]` 泛型 + RunContext 注入（凭据永不进 prompt/轨迹明文）；上下文策略插件（offload 压缩、工具结果蒸馏、不可信内容标注）；结构化输出即 output tool，校验失败自动重试独立计数。

审批 Deferred 模式：需审批工具使 run 以 DeferredToolRequests（validated_args 快照）停驻；外部批准/拒绝后从该工具处续跑，不重跑模型与已完成工具；跨进程靠 journal+签名 token。

## 4. Workflow 编排层

详见《loom-workflow-ir-design-20261212.md》，要点：

- **WorkflowSpec IR** 为枢纽：纯 JSON、版本化、canonical hash；语义与画布 Layout 分离；spec 内无任意代码，能力按名引用注册表。
- **10 种节点**：rule/skill/llm/agent/gate/human/branch/parallel/loop/subworkflow；parallel 为汇聚标记（join all/any/quorum），loop 为容器（max_rounds 硬闸、frame 隔离、carry 字段）。
- **状态**：typed state + 声明式读写 + reducer 并行合并；ValueRef 数据映射（$state/$const/$template/$node）；大对象 artifact 引用；无全局变量池。
- **条件表达式**：受限文法 + 白名单纯函数，build 期解析与类型检查，绝不执行任意代码。
- **执行语义**：就绪队列定序调度（不用 BSP 屏障）；多入边默认 OR、AND 显式 join；skip 传播；gate 回跳计数；节点级 checkpoint；暂停=快照+token，spec 变更拒绝恢复。
- **预算贯穿**：全局预算预留制向下划拨给 agent/llm 节点，usage 向上汇总。
- **静态校验** 17 条 build 期全量检查，CI 可独立运行。

## 5. Harness 预设与 Middleware

预设是装配配方不是新运行时：

```python
agent = simple_agent(model, tools=[search])
agent = deep_agent(model, tools=[...], workspace="./work")
agent = coding_agent(model, sandbox=DockerSandbox())
agent = research_agent(model, sources=[...])
```

Middleware 洋葱钩子：`on_model_call / on_reasoning / on_acting / on_check_permission`。官方 middleware：planning、filesystem 工作记忆、subagents、summarization(offload)、skills 注入、memory 注入、keypool、usage 记账、tracing(OTel)。用户 middleware 夹在 base 与 tail 之间、同名替换。

子 agent 定版为受约束委派 `agent.as_tool()`：独立 ctx（只传任务+显式引用）、子预算划拨、默认只读工具集、结构化结果、三硬闸同样生效。不做角色群聊、不做动态创建 worker。

## 6. 扩展系统

三级信任：builtin（官方包）/ catalog（应用白名单登记、scope 强制注入、只能收紧）/ external（MCP/Skills/第三方，默认需审批、hash 锁定、变更重审批、输出标记不可信）。

- Extension 协议：`register(registry)` 注册 tool/skill/node type/middleware/model provider；entry points 发现；清单声明权限，安装展示、运行时执法。
- MCP：client 把 MCP tools 转为本框架 Tool（描述 hash pinning 防 rug pull）；server 把 agent/workflow 暴露为 MCP tool，被外部画布当节点消费。
- Skills：兼容 SKILL.md 开放标准，渐进披露按需加载；脚本执行走沙箱+gate，来源与 hash 进轨迹。
- 不做：任意代码插件市场、千级内置集成（协议化替代数量）。

## 7. Studio

三大能力（2026-12-12 用户定版）：

1. **已有代码可视化**：AST 静态导入、绝不执行用户代码；Builder API 一等还原；通用模式识别（@tool→skill、Agent 实例化→agent、LLM 调用→llm、分支→条件边、循环→loop）；不透明代码降级 rule 节点如实标注；导入报告人工确认。
2. **可视化编排**：拖拽增删连线改条件；节点面板由注册表生成；编辑即校验，错误画布定位；产出 spec 与代码入口等价。
3. **导出 Python 脚本**：单文件可运行（Builder 声明式 + main 入口），`pip install loomai` 独立运行；往返无损；不透明节点函数桩+TODO 标明。

外加运行调试（节点着色、轨迹时间线、fork 重跑、变量查看）、审批收件箱、发布为 API/MCP/定时触发。自托管薄后端（React Flow + Vite + FastAPI + Postgres），不做多租户平台/渠道发布/插件市场。

## 8. 安全与确定性

least agency 默认（工具 allowlist、参数级策略、凭据 broker 注入、沙箱出站 allowlist、kill switch、全量审计）；lethal trifecta（私有数据+不可信输入+对外通信）同现强制 gate；非确定性隔离（clock/random/ids 经 ctx 注入）；记忆治理（append-only 事件为真相源，抽取视图可重建）。

## 9. 验证策略：Examples 先行

**原则：先写 Examples 当可执行规格，再写框架。** 每个 Example 先以目标 API 写成脚本（此时框架尚不存在），它同时是 API 设计评审、文档草稿和验收测试。框架实现以「Example 原样跑通」为完成标准，API 在 Example 写不顺时先改设计、不硬凑实现。

### Example 1：hello_agent —— 最小 Core（验证极简上手）

```python
# examples/01_hello_agent.py
from loom import simple_agent, tool, Budget

@tool(side_effect="read")
async def search(query: str) -> list[str]:
    """搜索资料"""
    return [f"result for {query}"]

agent = simple_agent(model="gpt-5.6-sol", tools=[search],
                     budget=Budget(tokens=20_000, steps=10))
result = await agent.run("帮我查一下 LOOM 框架的设计要点")
print(result.output, result.usage)
```

验证点：十行内跑通；工具契约从签名推导；预算执法（调小 tokens 触发结构化终止）；事件流可订阅；ScriptedModel 零 key 版同脚本跑通（CI 用）。

### Example 2：approval_agent —— 门禁与审批（验证招牌保证）

写工具（发邮件/写文件）默认需审批：run 停驻返回 DeferredToolRequests，打印 validated_args，批准后续跑、拒绝后模型收到拒绝理由改道。验证点：所见即所批；续跑不重跑模型；EXPLORE 只读模式下写工具直接 Deny。

### Example 3：research_workflow —— 编排（验证 IR 与 Runner）

IR 报告 §14 的研究报告流水线：plan(llm) → search(agent) ∥ fetch(skill) → join → write(llm) → gate（失败回跳重写 ≤2 次）→ human 审批 → publish(skill 需审批）。
验证点：并行汇聚、gate 回跳计数、human 暂停跨进程恢复（杀进程重启凭 token 继续）、预算划拨与汇总、轨迹 replay 100 次一致、spec JSON 与 Builder 产出同 hash。

### Example 4：deep_agent_task —— Harness 预设（验证长任务）

deep_agent 完成一个多步任务（规划→文件工作记忆→子 agent 委派→汇总），中途注入 steering 改向。
验证点：middleware 栈装配、子 agent 子预算与只读约束、offload 压缩后历史可回读、成本可归因到子任务。

### Example 5：mcp_and_skills —— 扩展（验证三级信任）

接一个公开 MCP server + 加载一个 SKILL.md，完成一次带外部工具的任务。
验证点：external 工具默认需审批；工具描述 hash 变更触发重审批；Skill 脚本走沙箱；轨迹记录来源与 hash。

### Example 6：studio_roundtrip —— 可视化闭环（验证 Studio 三大能力）

导入 Example 3 的脚本 → 画布展示节点图 → 改一处路由条件 → 导出 Python 脚本 → 独立运行 → 再导入。
验证点：AST 导入识别正确、不透明部分如实标注；导出脚本独立运行结果一致；再导入 spec_hash 不变。进阶：导入极光 practice_problems 现有 agent 代码生成可读节点图。

### 验证顺序与门禁

| 顺序 | Example | 对应阶段 | 通过标准 |
|---|---|---|---|
| 1 | hello_agent | P0 Core | 零 key（ScriptedModel）+ 真模型各跑通；预算终止结构化 |
| 2 | approval_agent | P0 Core | 审批停驻/续跑/拒绝改道全通 |
| 3 | research_workflow | P0 Workflow | 并行/gate 回跳/暂停恢复/replay 一致 |
| 4 | deep_agent_task | P1 Harness | 长任务完成且成本可归因 |
| 5 | mcp_and_skills | P1 扩展 | 默认审批 + hash 重审批 |
| 6 | studio_roundtrip | P2 Studio | 往返无损，导出独立运行 |

每个 Example 落地为 `examples/` 目录下可运行脚本 + 对应测试；Example 写不顺 = API 设计问题，先改设计文档再写实现。

## 10. 路线图

- **P0 Core+Workflow（第 1–6 周）**：Core 七件套 + WorkflowSpec IR + Runner + Builder + ScriptedModel。验收：Example 1–3 全绿；杀进程恢复零重跑；replay 100 次一致。
- **P1 Harness+扩展（第 7–10 周）**：deep_agent 预设、MCP client/server、Skills 加载器、OTel 导出、eval gate。验收：Example 4–5 全绿。
- **P2 Studio（第 11–14 周）**：AST 导入、画布编排、运行调试、审批收件箱、脚本导出。验收：Example 6 全绿；陌生人拖拽搭出 Example 3 并导出运行。
- **P3 发布冷启动**：v0.1.0、文档站、对比表、自有应用接入公开轨迹（sell 建联 Agent）、Show HN + 中文深文。
- **砍单**：TS 版、模型 profile 微调、插件市场、多租户、渠道发布、内置 RAG、长期记忆魔法、托管平台、角色群聊。

## 11. 待定决策

1. workflow 先并入 core 子包还是独立包（建议先子包、API 稳定后拆）。
2. Studio 前端栈（建议 React Flow + Vite + FastAPI 薄后端）。
3. 首个自用验证场景：sell 自动建联 Agent（2026-12-12 用户定版）。
4. IR 报告 §19 六项（表达式存字符串、parallel 标记式、多入边 OR、JSON Schema 真相源、spec 存储、触发器不进 IR），均附建议，待确认。
