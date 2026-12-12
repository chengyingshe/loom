# Workflow 泳道状态

## 当前任务
WF-T01：WorkflowSpec、节点 schema、ValueRef 基础模型。

## 已完成
- 建立 `loom.workflow` 包及顶层 WorkflowSpec、十类节点配置/通用字段、边、预算、策略、状态字段和 ValueRef 模型。
- 添加 schema 正反例测试（round-trip、agent 引用互斥、quorum 约束）。

## 测试
- `uv run pytest -x -q tests/workflow`：首次运行正在准备 uv 环境，结果待记录。

## 阻塞
- 无。

## 下一步
- 完成测试后提交并推送；继续实现 T02 受限表达式编译器。
