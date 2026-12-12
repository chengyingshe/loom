# Workflow 泳道状态

## 当前任务
WF-T03–T06：canonical/hash、能力注册表、静态校验器、状态/reducer。

## 已完成
- T01 WorkflowSpec、节点 schema、ValueRef 基础模型：`f030fac`。
- T02 受限表达式编译器：`d0e6b48`。
- 修复比较表达式 `in/not in` 对非容器右操作数的求值错误；GateCheck 使用 `schema_` alias=`schema` 避免遮蔽 Pydantic 属性：`dcc81ac`。
- 纳入 `uv.lock`，锁阻塞已解除：`dcc81ac`。
- T03 canonical JSON、节点/边排序、layout 排除、SHA-256 spec_hash、版本迁移骨架：`143ab39`。
- T04 按名称引用的 Capability/Registry，支持 kind、side_effect、trust、sha256 锁定元数据：`129f2e8`。
- T05 ValidationResult/17 项方向的静态检查基础（结构、可达性、表达式、注册表、预算、审批、状态字段、outputs 投影）：`129f2e8`。
- T06 StateStore、replace/append/extend/sum reducer 与 spec state 构造：`b2af7f3`。

## 真实测试结果
- 命令：`UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple UV_LOCK_TIMEOUT=600 uv run --extra dev pytest -x -q tests/workflow`
- 结果：`5 passed in 0.13s`（随后 T03–T06 增量后重复运行：`5 passed in 0.13s`）。
- 仅有 pytest-asyncio 关于默认 fixture loop scope 的 deprecation warning，无失败。

## 推送
- 当前分支 `lane/workflow` 已推送至 origin，最新提交：`b2af7f3`。

## 阻塞
- 无。

## 下一步
- 继续 T07 预算账本；随后 T08 journal/checkpoint（checkpoint_store 协议由本泳道定义导出），再做 T09 runner。
