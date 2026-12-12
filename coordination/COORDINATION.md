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

## 协调者裁决（2026-12-12 14:50，REQUESTS.md 两项）

1. Workflow 公共词汇：parallel 为汇聚标记节点（PRD D7/D8），join 模式 all/any/quorum 写在 parallel 节点 config；search/fetch/publish 等能力一律按名引用注册表（WF T04 registry），spec 内不内嵌实现；目标 API 名定为 ，checkpoint_store 协议由 Workflow 泳道 T08 定义并导出。
2. 审批续跑： 为公共类型，Core 泳道在 C11/C12 实现并从  顶层与  导出；字段沿用 Examples 现形态 requests / validated_args / pause_token / resume。
3. 测试命令统一：dev 依赖在 optional-dependencies，真实测试用 
=============================== warnings summary ===============================
.venv/lib/python3.15/site-packages/_pytest/config/__init__.py:1810
  /data/disk/loom/.venv/lib/python3.15/site-packages/_pytest/config/__init__.py:1810: PytestConfigWarning: No files were found in testpaths; consider removing or adjusting your testpaths configuration. Searching recursively from the current directory instead.
    self.args, self.args_source = self._decide_args(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 warning in 0.01s；裸 ============================= test session starts ==============================
platform linux -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /data/disk/loom
configfile: pyproject.toml
plugins: asyncio-1.5.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 0 items

=============================== warnings summary ===============================
.venv/lib/python3.15/site-packages/_pytest/config/__init__.py:1810
  /data/disk/loom/.venv/lib/python3.15/site-packages/_pytest/config/__init__.py:1810: PytestConfigWarning: No files were found in testpaths; consider removing or adjusting your testpaths configuration. Searching recursively from the current directory instead.
    self.args, self.args_source = self._decide_args(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
============================== 1 warning in 0.01s ============================== 会落到系统 pytest 并误报缺包。uv.lock 提交入仓。
