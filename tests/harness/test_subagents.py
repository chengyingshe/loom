import pytest

from loom import Budget, ScriptedModel, deep_agent
from loom.middleware import Middleware, MiddlewareStack


@pytest.mark.asyncio
async def test_as_tool_is_structured_and_read_only():
    child = deep_agent(model=ScriptedModel([{"text": "done"}]), budget=Budget(steps=2))
    delegated = child.as_tool(budget=Budget(steps=2))
    result = await delegated.call(task="read")
    assert result["output"] == "done"
    assert result["stop_reason"] is None
    assert delegated.side_effect == "read"


def test_middleware_same_name_replaces_in_place():
    class M(Middleware):
        name = "x"
    stack = MiddlewareStack([M(), M()])
    assert len(stack.items) == 1


@pytest.mark.asyncio
async def test_deep_agent_accepts_subagents():
    child = deep_agent(model=ScriptedModel(["child"]))
    parent = deep_agent(
        model=ScriptedModel([{"tool_call": {"name": "agent_delegate", "arguments": {"task": "x"}}}, "parent"]),
        subagents=[child],
    )
    result = await parent.run("delegate")
    assert result.output == "parent"
