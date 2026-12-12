# 泳道任务书：Core 内核（lane/core）

你是 LOOM 项目 Core 泳道的实现者。先读 `coordination/COORDINATION.md`、`docs/design/loom-prd-20261212.md` §3.1/§6、`docs/design/loom-complete-design-20261212.md` §3、`docs/design/loom-dev-plan-20261212.md` §4 Core 部分。

## 本轮目标（P0 第 1–3 周量，尽量多做，做完为止）

按开发计划 Core 任务 C01–C13 推进，优先级：
1. C02 骨架补齐：`src/loom/__init__.py`、`src/loom/core/__init__.py`、体量/import 边界检查脚本、tests 骨架。
2. C03 基础类型与结构化错误（types.py/errors.py）。
3. C04 四级事件与 seq 分配（events.py）。
4. C05 RunContext/Deps/非确定性注入（context.py）。
5. C06 Model 窄协议 + ScriptedModel/FakeModel（model.py/scripted.py）。
6. C07 Tool 契约与 schema 推导（tools.py）。
7. C08 ToolRegistry 白名单（registry.py）。
8. C09 Policy 三态三模式（policy.py）。
9. C10 Budget/UsageLedger 预留结算（budget.py）。
10. C11 middleware 四钩子（middleware.py）。
11. C12 Agent Loop 状态机（loop.py）：双队列、工具屏障并行、preflight 串行、结构化终止。
12. C13 Agent API + simple_agent 薄工厂 + 结构化输出 + sync 包装（agent.py），跑通 examples/01（examples 泳道编写，你对齐其 API；若 examples 未就绪，先按 PRD §6 的 Example 1 目标 API 实现并自带最小验证脚本放 tests/）。

## 硬约束

- Core <3000 行有效代码，运行时仅依赖 pydantic；禁止 import workflow/harness/extensions/studio。
- 禁止内核硬编码小工具上限；上限全部由 Budget/Tool 契约声明。
- 非确定性只能经 RunContext 注入（clock/id/random/model/tool I/O）。
- 凭据不进 prompt/journal/event。
- 只改 `src/loom/core/`、`src/loom/models/`、`src/loom/__init__.py`、`tests/core/`、`scripts/`（体量检查）、`coordination/STATUS-core.md`、`coordination/REQUESTS.md`。
- 每增量 commit+push lane/core；维护 STATUS-core.md；测试真实运行贴结果。
- 环境：`export PATH=$HOME/.local/bin:$PATH`；`UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv sync`。
