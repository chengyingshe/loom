# 快速开始

LOOM 支持 Python 3.11+，开发环境使用 `uv`：

```bash
uv sync --extra dev
uv run python examples/01_hello_agent.py
```

hello 示例默认使用 `ScriptedModel`，不需要 API key。只有在本地已配置模型
提供商环境时，才设置 `LOOM_REAL_MODEL=1`。

接着可以查看 `examples/02_approval_agent.py`（展示经过校验的写入参数和审批）
以及 `examples/03_research_workflow.py`（展示 WorkflowSpec 形态）。Core 与
Workflow 仍在 P0 开发中。
