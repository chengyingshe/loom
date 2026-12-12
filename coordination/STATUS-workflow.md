# Workflow 泳道状态

## 当前任务
WF-T07–T10、T13：预算账本、journal/checkpoint、确定性 Runner、Builder 公共 API。

## 已完成
- T07：`BudgetLedger` 支持全局 reserve/settle、使用量快照与恢复、超限结构化异常。
- T08：`Journal` pending-writes/outcome 事件；`CheckpointStore` 协议、内存与 JSONL 文件实现并导出。
- T09：Runner 按节点 id 的确定性 ready queue、完成 checkpoint、已完成节点恢复不重复执行、基础 skip 事件。
- T10/T13 基础协议面：parallel/loop/subworkflow schema 已有；Builder 导出 Workflow、节点构造器和 Runner API。
- examples/03 可导入并运行，`Workflow.run(..., checkpoint_store=...)` 公共形态可用；当前 Scripted/桩执行器仅验证调度，不冒充真实 LLM/tool 通过。

## 真实测试结果
- `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q` → `9 passed in 0.26s`。
- `PYTHONPATH=src ... uv run python examples/03_research_workflow.py` → `spec_hash` 输出、`completed run`；`json_matches_fixture: False`（Builder 当前仍为轻量公共 API，fixture 对齐待后续增量）。

## 阻塞/跨泳道
- Core 的真实模型、工具、审批执行器不在本泳道范围；当前 runner 仅执行确定性图调度桩。
- examples/03 fixture 精确对齐与 examples 文件改动属于 examples 泳道，未跨界修改。

## 下一步
- 补充 workflow 正反例测试：预算、checkpoint 崩溃续跑零重复、join/skip/replay 语义；细化 rule/branch/gate 执行器。
