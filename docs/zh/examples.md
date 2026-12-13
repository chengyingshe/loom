# 示例

可执行示例是早期运行时的 API 合约。在仓库根目录使用 Python 3.11+ 运行：

```bash
export PYTHONPATH=src
python examples/01_hello_agent.py
python examples/02_approval_agent.py
python examples/03_research_workflow.py
python examples/04_deep_agent_task.py
python examples/05_mcp_and_skills.py
python examples/06_studio_roundtrip.py
python examples/07_sell_outreach.py
python examples/deep_research_agent/research.py
python examples/medical_assistant/medical_assistant.py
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

## 4. Deep-agent harness

[`04_deep_agent_task.py`](https://github.com/chengyingshe/loom/blob/main/examples/04_deep_agent_task.py) 展示已完成的 P1 preset，包含确定性规划和文件系统记忆。

## 5. MCP 与 Skills

[`05_mcp_and_skills.py`](https://github.com/chengyingshe/loom/blob/main/examples/05_mcp_and_skills.py) 展示本地 MCP 发现、描述变化后的信任重新审批，以及沙箱化 Skills 执行。

## 6. Studio 往返

[`06_studio_roundtrip.py`](https://github.com/chengyingshe/loom/blob/main/examples/06_studio_roundtrip.py) 导入、编辑、导出并独立执行 WorkflowSpec，同时保持 canonical hash 不变。

## 7. Sell outreach

[`07_sell_outreach.py`](https://github.com/chengyingshe/loom/blob/main/examples/07_sell_outreach.py) 展示人工确认发送、抑制列表复查和已批准载荷幂等性。

## 演示

[`deep_research_agent`](https://github.com/chengyingshe/loom/blob/main/examples/deep_research_agent/) 和 [`medical_assistant`](https://github.com/chengyingshe/loom/blob/main/examples/medical_assistant/) 提供仅使用本地 fixture、不会调用网络或模型的确定性演示。

七个示例和两个 demo 都是可执行规范；测试会确保公共 API 变化后仍然可运行。
