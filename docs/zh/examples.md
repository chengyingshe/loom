# 示例

可执行示例是早期运行时的 API 合约。在仓库根目录使用 Python 3.11+ 运行：

```bash
export PYTHONPATH=src
python examples/01_hello_agent.py
python examples/02_approval_agent.py
python examples/03_research_workflow.py
```

## 1. Hello agent

[`01_hello_agent.py`](https://github.com/chengyingshe/loom/blob/main/examples/01_hello_agent.py)
展示带类型工具、确定性 `ScriptedModel` 和硬 `Budget` 的 `simple_agent`。默认无需
凭据；只有在环境已配置模型提供方时才设置 `LOOM_REAL_MODEL=1`。

## 2. 审批与策略

[`02_approval_agent.py`](https://github.com/chengyingshe/loom/blob/main/examples/02_approval_agent.py)
展示审批前的参数校验、批准后的继续执行、拒绝分支，以及 EXPLORE 模式拒绝写操作且
不执行工具。

## 3. 研究工作流

[`03_research_workflow.py`](https://github.com/chengyingshe/loom/blob/main/examples/03_research_workflow.py)
编排 plan → 并行收集 → join → write → 质量门禁 → 人工审批 → publish。JSON fixture
会与 Builder 生成的 canonical spec 做校验。

三个示例都会在 CI 中实际执行，确保公共 API 变化后仍然可运行。
