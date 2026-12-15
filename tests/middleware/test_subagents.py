import pytest

from loom import Budget, ScriptedModel, deep_agent


@pytest.mark.asyncio
async def test_subagent_returns_uniform_envelope_and_isolated_stack():
    child = deep_agent(model=ScriptedModel([{"text": "child"}]), budget=Budget(steps=2))
    tool = child.as_tool(budget=Budget(steps=2))
    result = await tool.call(task="read")
    assert set(result) == {"status", "output", "usage", "stop_reason", "artifacts", "journal_digest", "error"}
    assert result["status"] == "success"
    assert child.loop.middleware is not None


@pytest.mark.asyncio
async def test_subagent_depth_limit_is_structured():
    child = deep_agent(model=ScriptedModel(["child"]))
    tool = child.as_tool(max_depth=0)
    result = await tool.call(task="recurse")
    assert result["status"] == "error"
    assert result["stop_reason"]["code"] == "recursion_depth_exceeded"


def test_delegate_tool_requires_task_schema():
    child = deep_agent(model=ScriptedModel(["child"]))
    delegated = child.as_tool()
    assert delegated.schema["required"] == ["task"]
