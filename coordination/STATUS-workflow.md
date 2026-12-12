# Workflow 泳道状态

## 当前任务
WF-T07–T10、T13：预算账本、journal/checkpoint、确定性 Runner、Builder 公共 API。

## 已完成
- T07：`BudgetLedger` 支持全局 reserve/settle、使用量快照与恢复、超限结构化异常。
- T08：`Journal` pending-writes/outcome 事件；`CheckpointStore` 协议、内存与 JSONL 文件实现并导出。
- T09：Runner 按节点 id 的确定性 ready queue、完成 checkpoint、已完成节点恢复不重复执行、基础 skip 事件；多入边按 OR 触发，retry 边不作为前置依赖。
- T10/T13 基础协议面：parallel/loop/subworkflow schema 已有；Builder 导出 Workflow、节点构造器和 Runner API。
- Builder 输出与 `examples/03_research_workflow.json` 精确对齐，未修改 examples fixture；canonical hash 同步稳定。
- 当前 Scripted/桩执行器仅验证调度，不冒充真实 LLM/tool 通过。

## 真实测试结果
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q` → `9 passed in 0.11s`。
- fixture equality 检查 → `True`。
- `PYTHONPATH=src uv run python examples/03_research_workflow.py` → `json_matches_fixture: True`、`completed run`；运行后已清理 `.loom-checkpoints`。

## 阻塞/跨泳道
- Core 的真实模型、工具、审批执行器不在本泳道范围；当前 runner 仅执行确定性图调度桩。
- examples 文件未修改；fixture 对齐通过 Builder/canonical 实现完成。

## 下一步
- 补充更完整的 workflow 正反例：预算执法、checkpoint 崩溃续跑零重复、join all/any/quorum、loop/subworkflow frame、rule/branch/gate 实际执行器与 replay。
