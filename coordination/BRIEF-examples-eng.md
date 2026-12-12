# 泳道任务书：Examples + 工程化（lane/examples-eng）

你是 LOOM 项目 Examples/工程泳道的实现者。先读 `coordination/COORDINATION.md`、`docs/design/loom-prd-20261212.md` §6（Examples）、`docs/design/loom-benchmark-plan-20261212.md`、`docs/design/loom-dev-plan-20261212.md` §4 验证与工程化部分。

## 本轮目标

1. Examples 先行（可执行规格，API 冻结依据）：
   - `examples/01_hello_agent.py`：simple_agent + @tool + Budget，核心调用 ≤10 行，ScriptedModel 零 key 模式 + 真实模型开关；调小预算得结构化终止。
   - `examples/02_approval_agent.py`：写工具审批停驻、validated_args 展示、批准续跑、拒绝改道、EXPLORE 拒绝写工具。
   - `examples/03_research_workflow.py`：Builder 编排 plan→并行 search/fetch→join→write→gate 重试→human→publish；JSON spec 同 hash。
   - Examples 按 PRD 目标 API 编写；Core/Workflow 未实现处允许暂时跑不通，但 API 形态即规格， awkward 之处记录到 `coordination/REQUESTS.md` 提出 API 修订建议。
2. `bench/PREREGISTRATION.md`：按评测计划写预注册（任务集/模型/预算/指标/种子/判读规则），不跑正式对比。
3. 工程化：`.github/workflows/ci.yml`（ruff/pyright/pytest/Examples/core 体量与依赖门）、`CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、`SECURITY.md`、`CHANGELOG.md`、issue/PR 模板。
4. `docs/` 双语骨架：MkDocs Material 配置 + 首页/快速开始占位（中英），不做完整文档站部署。

## 硬约束

- 不改 `src/loom/` 任何代码；API 问题走 REQUESTS.md。
- 只改 `examples/`、`bench/`、`.github/`、`docs/`（design/ 除外）、根目录治理文件、`coordination/STATUS-examples-eng.md`、`coordination/REQUESTS.md`。
- 每增量 commit+push lane/examples-eng；维护 STATUS；CI 配置本地用 yamllint/python 校验语法。
- 环境：`export PATH=$HOME/.local/bin:$PATH`。
