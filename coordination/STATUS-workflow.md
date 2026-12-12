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
- T02 受限表达式编译器已实现，含白名单函数、AST 禁止调用/下标/私有属性与测试，已提交并推送：`d0e6b48`。

## 测试结果
- `uv run pytest -x -q tests/workflow` 未能完成：uv 因其他并发 uv 进程持有 `pydantic-core` 缓存锁，等待 300 秒后退出；当前环境也没有可直接调用的 Python/pytest。已用提交前静态编译检查替代，但未冒充 pytest 通过。

## 阻塞
- 依赖缓存锁/共享 uv 进程导致真实 pytest 无法启动；需协调者在独占 uv 环境重跑。

## 下一步
- 依赖环境恢复后真实运行 `tests/workflow`，修正发现的问题，再继续 T03 canonical/hash。
