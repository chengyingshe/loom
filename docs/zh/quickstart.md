# 快速开始

需要 Python 3.11 或更新。首个版本发布后，可从 PyPI 安装：

```bash
pip install loom-runtime  # v0.0.1 发布后生效
```

从源码开发时：

```bash
git clone https://github.com/chengyingshe/loom.git
cd loom
uv sync --extra dev
```

## Hello agent（零 key）

```bash
uv run python examples/01_hello_agent.py
```

使用确定性 `ScriptedModel` 运行，无需 API key。该 Example 即极小 API 的可执行规格：

```python
from loom import Budget, ScriptedModel, simple_agent, tool

@tool(side_effect="read")
async def search(query: str) -> list[str]:
    """Return a small set of search results."""
    return [f"result for {query}"]

agent = simple_agent(model=ScriptedModel([...]), tools=[search],
                     budget=Budget(tokens=20_000, steps=10))
result = await agent.run("查一下 LOOM 框架的设计要点")
print(result.output, result.usage)
```

调小预算，运行会以 `budget_exceeded` 结构化终止，而不是失控跑下去。

## 审批 Agent

```bash
uv run python examples/02_approval_agent.py
```

写工具会让运行停驻，返回携带已校验参数的 `DeferredToolRequests`。批准后从该调用处原地续跑——模型与已完成工具不重跑；拒绝则把结构化拒绝理由回喂模型改道。`EXPLORE` 策略模式下写工具直接被拒绝。

## 研究工作流

```bash
uv run python examples/03_research_workflow.py
```

Builder 编排：plan → 并行 search/fetch → 汇聚 → write → gate 重试 → 人工确认 → publish。同一工作流的 JSON 形式（`examples/03_research_workflow.json`）hash 完全一致。

## 测试

```bash
uv run --extra dev pytest -x -q
```
