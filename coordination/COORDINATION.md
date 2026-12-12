# LOOM 多智能体协同开发约定

## 泳道与分支（git worktree 隔离）

| 泳道 | 分支 | worktree 目录 | 负责范围 |
|---|---|---|---|
| Core | `lane/core` | `/data/disk/loom-core` | `src/loom/core/`、`src/loom/models/`、`tests/core/` |
| Workflow | `lane/workflow` | `/data/disk/loom-workflow` | `src/loom/workflow/`、`tests/workflow/` |
| Examples+工程 | `lane/examples-eng` | `/data/disk/loom-examples` | `examples/`、`bench/`、`.github/`、`docs/`（design 除外）、治理文件 |

主仓目录 `/data/disk/loom` 为 main 分支，由协调者（Muse）管理合并，各泳道不得直接改 main。

## 规则

1. 只改自己泳道的文件；跨泳道需求写进 `coordination/REQUESTS.md` 并在报告中提出，不直接改对方代码。
2. 接口契约以 `docs/design/` 五份文档为准；契约变更必须先在 REQUESTS.md 提出并等协调者确认后同步文档。
3. 每完成一个可验证增量就 commit（英文 conventional commits），并 push 自己的分支；禁止 force push。
4. 测试必须真实运行并贴出结果；禁止用 mock 冒充真实通过（ScriptedModel 是设计内组件，不算 mock 冒充）。
5. 禁止把任何密钥、token、env 值写入代码、日志、commit 或报告。
6. 每个泳道维护 `coordination/STATUS-<lane>.md`：当前任务、已完成、阻塞、下一步。
7. Python 环境：`~/.local/bin/uv`，`uv sync` 建 venv（Python 3.12 由 uv 管理）；pip 走镜像时用 `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple`。
8. 内存约束：服务器 3.6G，三泳道并行；禁止跑重型构建/大内存任务，测试用 `pytest -x -q`。
