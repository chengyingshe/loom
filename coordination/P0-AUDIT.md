# P0 完整性审计（lane/core）

审计依据：PRD §3.1 CORE-1..9、§3.2 WF-1..9，以及 `loom-dev-plan-20261212.md` P0 出口。审计日期：2026-12-13。结论只根据当前实现和可定位测试，不把桩或未测能力算作已实现。

## Core

| 需求 | 状态 | 证据测试 | 缺口/说明 |
|---|---|---|---|
| CORE-1 Agent loop | 部分 | `tests/core/test_round5.py::test_tool_then_text_full_chain`; `test_parallel_tool_barrier`; `tests/core/test_p0_contracts.py::test_steering_and_follow_up_queues_obey_read_write_barriers` | steering/follow-up 双队列与读并行/写串行屏障已实现；prepare 收口策略仍未实现。 |
| CORE-2 Tool 契约 | 部分 | `tests/core/test_foundation.py::test_tool_schema_and_registry`; `tests/core/test_round5.py::test_approval_approve_and_reject_continue_to_text` | schema/注册/审批存在；参数校验失败 ModelRetry、ToolFailed 终局、大结果 artifact 引用未实现。 |
| CORE-3 Event 流 | 部分 | `tests/core/test_foundation.py::test_event_sequence` | typed seq 事件流存在；loop 尚未把 agent/turn/message/tool 事件完整写入 stream，stream/run 分层和 AG-UI 映射未实现。 |
| CORE-4 Policy 门禁 | 部分 | `tests/core/test_round5.py::test_explore_deny_is_structured`; `test_approval_approve_and_reject_continue_to_text` | 三态和 EXPLORE 基础路径存在；DEFAULT/DONT_ASK 完整语义、规则收紧、批准沉淀、参数校验后不可改写未证明/未实现。 |
| CORE-5 Budget | 部分 | `tests/core/test_foundation.py::test_budget_is_structured`; `tests/core/test_round5.py::test_budget_exceeded_is_structured` | steps/token/cost 基础计账存在；墙钟/per-tool 硬上限、预设、续跑和单次粒度出口未完整实现。 |
| CORE-6 Journal/Trajectory | 部分 | `tests/workflow/test_runner.py::test_replay_is_identical`; `tests/core/test_round5.py::test_replay_is_deterministic`; `tests/core/test_p0_contracts.py::test_journal_intent_outcome_is_append_only_and_completed_write_is_not_replayed` | core loop 已持久化 append-only intent/outcome 并按稳定 call key 跳过已完成工具；分支树/fork/live-rerun 仍未实现。 |
| CORE-7 Model 窄协议 | 已实现（范围内） | `tests/core/test_foundation.py::test_scripted_model`; `tests/core/test_round5.py::test_openai_compatible_adapter_request_and_tool_call` | `complete` 协议、ScriptedModel、OpenAI-compatible 适配器已覆盖；真实网络流式运行和 KeyPool 仍非本轮 P0 证据。 |
| CORE-8 上下文与依赖 | 部分 | `tests/core/test_round5.py::test_middleware_order`; `tests/core/test_p0_contracts.py::test_structured_output_retries_independently_then_stops_structured` | structured output 独立重试与结构化终止已实现；offload、结果蒸馏、不可信标注仍未实现。 |
| CORE-9 审批 Deferred | 部分 | `tests/workflow/test_runner.py::test_human_pause_resumes_across_runner_instances`; `tests/core/test_round5.py::test_approval_approve_and_reject_continue_to_text`; `tests/core/test_p0_contracts.py::test_deferred_pause_resumes_across_loop_instances_from_journal` | validated_args 快照、journal 恢复和进程内续跑存在；签名 token、拒绝后的结构化改道未完整实现。 |

## Workflow

| 需求 | 状态 | 证据测试 | 缺口/说明 |
|---|---|---|---|
| WF-1 WorkflowSpec IR | 已实现（范围内） | `tests/workflow/test_spec.py` | JSON 模型、spec_version/canonical hash 已覆盖；layout 分离和能力安全边界需后续强化。 |
| WF-2 十种节点 | 部分 | `tests/workflow/test_runner.py::test_rule_branch_and_gate_are_structured`; `test_loop_budget_declared_and_subworkflow_frame` | 节点类型和基础执行器存在；各节点 config schema/确定性声明不完整。 |
| WF-3 状态模型 | 部分 | `tests/workflow/test_runner.py::test_loop_budget_declared_and_subworkflow_frame` | typed state、声明式 writes 拒绝、reducers、ValueRef 五种引用解析已补；artifact 解析与严格 frame 隔离仍待补强。 |
| WF-4 条件表达式 | 已实现（范围内） | `tests/workflow/test_expr.py`; `tests/workflow/test_runner.py::test_rule_branch_and_gate_are_structured` | 受限表达式编译/执行已覆盖；更完整类型检查需后续补强。 |
| WF-5 执行语义 | 部分 | `tests/workflow/test_runner.py::test_join_modes`; `test_loop_budget_declared_and_subworkflow_frame` | 就绪队列、join、loop max_rounds 基础存在；skip 传播、gate 回跳计数、取消/超时和完整 OR/parallel 语义未完整实现。 |
| WF-6 静态校验 | 部分 | `tests/workflow/test_spec.py` | `spec.validate()`、节点 id/终点/可达性与既有检查已补；17 条逐条非法 spec 契约测试及完整数据流/环/预算检查仍待补。 |
| WF-7 Checkpoint 与恢复 | 部分 | `tests/workflow/test_runner.py::test_checkpoint_crash_resume_does_not_repeat_completed_node`; `test_human_pause_resumes_across_runner_instances`; `test_file_checkpoint_round_trip` | 节点 checkpoint/human 恢复与 canonical hash 变更拒绝已补；暂停签名 token 和写工具崩溃矩阵仍待补。 |
| WF-8 预算贯穿 | 部分 | `tests/workflow/test_runner.py::test_budget_excess_is_structured_stop` | 节点步数预算和结构化停止存在；全局预留/向下划拨/usage 向上汇总/续跑结算未完整实现。 |
| WF-9 Builder API | 部分 | `tests/workflow/test_spec.py`; `tests/workflow/test_runner.py::test_registered_llm_agent_and_skill_execute` | Builder、代码导出和 canonical hash 基础存在；完整 IR↔Builder 往返无损及所有节点声明覆盖不足。 |

## P0 出口核对

- Example 1–3：待本轮真实运行记录；
- pytest：待本轮真实运行记录；
- core <3000 行/单依赖：未在本审计中重新量化；
- 崩溃注入写副作用零重复：workflow 节点 checkpoint 有测试，core tool intent/outcome 尚不足；
- 未审批写执行为 0：已有审批测试，但尚未覆盖并行混合调用和跨进程恢复；
- 预算超支≤单次调用粒度：steps 基础路径有测试，token/cost/wall/per-tool 尚不足。

本表先于补缺口提交，避免把本轮新增测试或实现倒填为既有证据。
