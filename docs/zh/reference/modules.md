# 模块

| 模块 | 职责 |
| --- | --- |
| `loom.core.types` / `errors` | 消息、用量、运行结果、停止原因、结构化错误。 |
| `loom.core.events` | 四级类型化事件流（agent/turn/message/tool），`seq` 单调递增。 |
| `loom.core.context` | `RunContext`、依赖注入、确定性时钟/ID 注入。 |
| `loom.core.model` / `scripted` | Model 窄协议；`ScriptedModel`/`FakeModel` 零 key 确定性运行。 |
| `loom.core.tools` / `registry` | `@tool` 契约与 schema 推导；实例注册表、catalog 白名单、scope 注入。 |
| `loom.core.policy` | Allow/Deny/RequireApproval 门禁；DEFAULT/EXPLORE/DONT_ASK；只能收紧的组合。 |
| `loom.core.budget` | 预算与用量账本，预留/结算支撑并行子预算。 |
| `loom.core.loop` / `agent` | Agent loop 状态机；`Agent[Deps, Output]`、`simple_agent`、结构化输出。 |
| `loom.core.journal` / `checkpoint` / `approval` / `replay` | append-only 轨迹、可恢复快照、签名 token 的 deferred 审批、replay/fork。 |
| `loom.models.openai_compat` | OpenAI 兼容模型适配（可选 extra；core 保持轻依赖）。 |
| `loom.workflow` | WorkflowSpec IR、表达式语言、canonical hash、静态校验、确定性 Runner、Builder、代码导出。 |

规划中的层：`loom.harness`（预设 + middleware）、`loom.extensions`（MCP/Skills）、Studio 可视化编辑器。路线图见 README。
