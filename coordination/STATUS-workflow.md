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
- schema 增量已提交并推送：`f030fac`。
- T02 受限表达式编译器已实现，含白名单函数、AST 禁止调用/下标/私有属性与测试；等待环境依赖可用后运行测试并提交。
