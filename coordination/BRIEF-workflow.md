# 泳道任务书：Workflow IR（lane/workflow）

你是 LOOM 项目 Workflow 泳道的实现者。先读 `coordination/COORDINATION.md`、`docs/design/loom-workflow-ir-design-20261212.md`（全文）、`docs/design/loom-prd-20261212.md` §3.2、`docs/design/loom-dev-plan-20261212.md` §4 Workflow 部分。

## 本轮目标（P0 第 1–4 周量，尽量多做）

按开发计划 WF-T01–T13 推进，优先级：
1. T01 spec 模型与十节点 schema（spec.py/nodes.py/values.py）。
2. T02 表达式语言：字符串存储、编译期 AST、白名单纯函数、禁止 dunder/任意调用（expr.py）。
3. T03 canonical JSON + spec_hash + 版本迁移骨架（canonical.py）。
4. T04 注册表接口（registry.py）：节点/工具/skill 按名引用，external hash 锁定字段。
5. T05 17 条静态校验器（validate.py）。
6. T06 状态/reducer/ValueRef/artifact 引用（state.py）。
7. T07 预算账本：全局预留、子预算划拨结算（budget.py，可先独立实现，Core Budget 就绪后对齐）。
8. T08 journal/checkpoint（journal.py/checkpoint.py）：pending writes 先落 journal 再合并状态。
9. T09 Runner 调度：确定性 ready queue、skip 传播、激活实例标识（runner.py）。
10. T10 parallel join（all/any/quorum）/loop 容器/subworkflow。
11. T13 确定性节点执行器 rule/branch/gate（executors.py）。

Core 接口未就绪处先用协议/桩对齐 PRD 定义，不阻塞静态面；llm/agent/skill 执行器（T14）等 Core 冻结后下一轮。

## 硬约束

- spec 无任意代码；Layout 与语义分离、布局不进 hash；多入边默认 OR，AND 必须显式 parallel。
- 表达式语言不扩容：无正则/日期/随机/切片/任意调用。
- 只改 `src/loom/workflow/`、`tests/workflow/`、`coordination/STATUS-workflow.md`、`coordination/REQUESTS.md`。
- 每增量 commit+push lane/workflow；维护 STATUS-workflow.md；测试真实运行贴结果，含校验器正反例与 hash 稳定性测试。
- 环境：`export PATH=$HOME/.local/bin:$PATH`；`UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv sync`。
