# Workflow 泳道状态

## 当前任务
WF-T07–T10、T13：预算账本、journal/checkpoint、确定性 Runner、Builder 公共 API。

## 已完成
- T07：`BudgetLedger` 支持全局 reserve/settle、使用量快照与恢复、超限结构化终止。
- T08：`Journal` pending-writes/outcome 事件；`CheckpointStore` 协议、内存与 JSONL 文件实现并导出。
- T09：Runner 按节点 id 的确定性 ready queue、完成 checkpoint、已完成节点恢复不重复执行；中途中断后恢复跳过已完成节点。
- T10/T13：join all/any/quorum 执行器与正反例；loop 预算/配置上限；subworkflow 子图 frame；rule/branch/gate 实际求值；replay 结果与 canonical hash 一致。
- Builder 输出与 `examples/03_research_workflow.json` 精确对齐，未修改 examples fixture；canonical hash 同步稳定。
- 当前 Scripted/桩执行器仅验证调度，不冒充真实 LLM/tool 通过。

## 真实测试结果
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q` → `19 passed in 0.41s`。
- fixture equality 检查 → `True`。
- `PYTHONPATH=src uv run python examples/03_research_workflow.py` 真实输出：
  - `spec_hash: f3742a1139bcbd206aa22e7a82d5369c4f3ee96fbb773874d0db9c5d57252673`
  - `json_matches_fixture: True`
  - `completed run`
- 运行后已清理 `.loom-checkpoints`。

## 阻塞/跨泳道
- Core 的真实模型、工具、审批执行器不在本泳道范围；当前 runner 仅执行确定性图调度桩。
- examples 文件未修改；fixture 对齐通过 Builder/canonical 实现完成。

## 本轮改动
- `src/loom/workflow/runner.py`
- `tests/workflow/test_runner.py`
- `coordination/STATUS-workflow.md`
