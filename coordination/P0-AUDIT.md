# P0 完整性审计（lane/core）

审计依据：PRD §3.1 CORE-1..9、§3.2 WF-1..9，以及 `loom-dev-plan-20261212.md` P0 出口。审计日期：2026-12-13。结论只根据当前实现和可定位测试，不把桩或未测能力算作已实现。

## Core

| 需求 | 状态 | 证据测试 | 缺口/说明 |
|---|---|---|---|
| CORE-1 Agent loop | 部分 | `tests/core/test_round5.py::test_tool_then_text_full_chain`; `test_parallel_tool_barrier`; `tests/core/test_p0_contracts.py::test_steering_and_follow_up_queues_obey_read_write_barriers` | steering/follow-up 双队列与读并行/写串行屏障已实现；prepare 收口策略仍未实现。 |
| CORE-2 Tool 契约 | 部分 | `tests/core/test_foundation.py::test_tool_schema_and_registry`; `tests/core/test_round5.py::test_approval_approve_and_reject_continue_to_text` | schema/注册/审批存在；参数校验失败 ModelRetry、ToolFailed 终局、大结果 artifact 引用未实现。 |
| CORE-3 Event 流 | 已实现（范围内） | `tests/core/test_foundation.py::test_event_sequence`; `tests/core/test_p0_hardening.py::test_loop_emits_typed_agent_turn_message_and_tool_events`; `test_event_stream_ag_ui_and_context_offload`; `test_ag_ui_mapping_covers_all_core_event_types` | loop typed 事件单调 seq；EventStream 提供 stream/run 分层；AG-UI 映射使用 `RUN_*`、`STEP_*`、`TEXT_MESSAGE_*`、`TOOL_CALL_*` 真实类型名并有完整性测试。 |
| CORE-4 Policy 门禁 | 已实现（范围内） | `tests/core/test_round5.py::test_explore_deny_is_structured`; `tests/core/test_p0_hardening.py::test_policy_approval_is_exact_and_budget_presets_exist` | DEFAULT/DONT_ASK 收紧；external 工具首次 require_approval、精确工具+参数批准后 allow、参数变化再次 require_approval；deny 规则只收紧；validated_args 先校验后进入 policy/执行。 |
| CORE-5 Budget | 已实现（范围内） | `tests/core/test_foundation.py::test_budget_is_structured`; `tests/core/test_round5.py::test_budget_exceeded_is_structured`; `tests/core/test_p0_hardening.py::test_policy_approval_is_exact_and_budget_presets_exist`; `tests/core/test_p0_contracts.py::test_per_tool_wall_timeout_cancels_side_effect_and_stops_structured`; `test_global_wall_timeout_cancels_slow_model_chain_structured`; `test_timeout_recovery_resumes_without_replaying_completed_journal_write` | wall/per-tool 计数、`asyncio.wait_for` 硬取消、慢工具取消后无 outcome、副作用未完成、全局慢模型链结构化停止，以及超限后续跑且已完成 journal 写不重复均有契约证据。 |
| CORE-6 Journal/Trajectory | 部分 | `tests/workflow/test_runner.py::test_replay_is_identical`; `tests/core/test_round5.py::test_replay_is_deterministic`; `tests/core/test_p0_contracts.py::test_journal_intent_outcome_is_append_only_and_completed_write_is_not_replayed` | core loop 已持久化 append-only intent/outcome 并按稳定 call key 跳过已完成工具；分支树/fork/live-rerun 仍未实现。 |
| CORE-7 Model 窄协议 | 已实现（范围内） | `tests/core/test_foundation.py::test_scripted_model`; `tests/core/test_round5.py::test_openai_compatible_adapter_request_and_tool_call` | `complete` 协议、ScriptedModel、OpenAI-compatible 适配器已覆盖；真实网络流式运行和 KeyPool 仍非本轮 P0 证据。 |
| CORE-8 上下文与依赖 | 已实现（范围内） | `tests/core/test_round5.py::test_middleware_order`; `tests/core/test_p0_contracts.py::test_structured_output_retries_independently_then_stops_structured`; `tests/core/test_p0_hardening.py::test_event_stream_ag_ui_and_context_offload` | RunContext 泛型、超阈值结果 artifact offload/回读、distill 与不可信标注已覆盖。 |
| CORE-9 审批 Deferred | 部分 | `tests/workflow/test_runner.py::test_human_pause_resumes_across_runner_instances`; `tests/core/test_round5.py::test_approval_approve_and_reject_continue_to_text`; `tests/core/test_p0_contracts.py::test_deferred_pause_resumes_across_loop_instances_from_journal` | validated_args 快照、journal 恢复和进程内续跑存在；签名 token、拒绝后的结构化改道未完整实现。 |

## Workflow

| 需求 | 状态 | 证据测试 | 缺口/说明 |
|---|---|---|---|
| WF-1 WorkflowSpec IR | 已实现（范围内） | `tests/workflow/test_spec.py` | JSON 模型、spec_version/canonical hash 已覆盖；layout 分离和能力安全边界需后续强化。 |
| WF-2 十种节点 | 部分 | `tests/workflow/test_runner.py::test_rule_branch_and_gate_are_structured`; `test_loop_budget_declared_and_subworkflow_frame` | 节点类型和基础执行器存在；各节点 config schema/确定性声明不完整。 |
| WF-3 状态模型 | 已实现（范围内） | `tests/workflow/test_p0_wf6_wf3.py::test_reducers_and_write_declaration_are_enforced`; `test_artifact_reference_is_opaque_and_path_refs_resolve`; `test_subworkflow_frame_does_not_write_parent_undeclared_key` | typed state、声明式 writes、reducers、ValueRef 与 artifact 不透明引用、subworkflow frame 隔离均有契约证据。 |
| WF-4 条件表达式 | 已实现（范围内） | `tests/workflow/test_expr.py`; `tests/workflow/test_runner.py::test_rule_branch_and_gate_are_structured` | 受限表达式编译/执行已覆盖；更完整类型检查需后续补强。 |
| WF-5 执行语义 | 部分 | `tests/workflow/test_runner.py::test_join_modes`; `test_loop_budget_declared_and_subworkflow_frame`; `tests/workflow/test_p0_wf5_wf7_wf8.py::test_timeout_is_structured_terminal_result` | 就绪队列、join、loop max_rounds 与节点超时结构化终止有证据；gate 回跳/fallback 与协作式取消仍待补。 |
| WF-6 静态校验 | 已实现（范围内） | `tests/workflow/test_p0_wf6_wf3.py::test_static_contracts_are_machine_readable` | 20 个参数化非法 spec 断言覆盖稳定 error code，另有 state/reducer/ValueRef/artifact/frame 契约测试；结构、可达性、环、边形态、表达式、注册表、预算边界均可独立校验。 |
| WF-7 Checkpoint 与恢复 | 部分 | `tests/workflow/test_runner.py::test_checkpoint_crash_resume_does_not_repeat_completed_node`; `test_human_pause_resumes_across_runner_instances`; `tests/workflow/test_p0_wf5_wf7_wf8.py::test_pause_token_rejects_tampering` | 节点 checkpoint/human 恢复、canonical hash 变更拒绝与 HMAC 暂停 token 篡改拒绝有证据；写工具崩溃矩阵仍待补。 |
| WF-8 预算贯穿 | 部分 | `tests/workflow/test_runner.py::test_budget_excess_is_structured_stop`; `tests/workflow/test_p0_wf5_wf7_wf8.py::test_child_budget_is_isolated_and_rolls_up_actual_usage` | 全局预留、子预算隔离、实际 usage 向上汇总、未用额度退还和结构化超限均有契约证据；跨 checkpoint 续跑结算仍待补。 |
| WF-9 Builder API | 已实现（范围内） | `tests/workflow/test_builder_roundtrip.py::test_builder_declares_all_ten_node_types`; `test_ir_builder_roundtrip_preserves_canonical_hash_for_random_specs`; `tests/studio/test_importer.py::test_export_import_round_trip_preserves_spec_hash` | Builder 覆盖 rule/skill/llm/agent/gate/human/branch/parallel/loop/subworkflow 十种节点；`Workflow.from_spec()` 保留完整 IR，随机 spec 往返 canonical hash 一致。Studio 导入器提供节点/边识别率；15 个通用 Python 文件语料的文件覆盖率为 100%，逐文件报告仍需结合候选计数解读。Example 3/6 仓内独立运行通过；全新 wheel venv 验收受环境缺少 `python` 可执行文件阻塞，已如实记录。 |

## P0 出口核对

- Example 1–3：2026-12-13 第三轮协调者独立真实运行均 exit 0（Example3 json_matches_fixture: True）；
- pytest：本轮真实运行 `uv run --extra dev pytest -q` 95 passed（1 warning，三泳道合并后主仓复测）；
- core <3000 行/单依赖：未在本审计中重新量化；
- 崩溃注入写副作用零重复：workflow 节点 checkpoint 有测试，core tool intent/outcome 尚不足；
- 未审批写执行为 0：已有审批测试，但尚未覆盖并行混合调用和跨进程恢复；
- 预算超支≤单次调用粒度：steps 基础路径有测试，token/cost/wall/per-tool 尚不足。

本表先于补缺口提交，避免把本轮新增测试或实现倒填为既有证据。
