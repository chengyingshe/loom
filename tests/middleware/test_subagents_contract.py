import pytest

from loom import Budget, ModelEvent, ScriptedModel, deep_agent, tool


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


@pytest.mark.asyncio
async def test_child_usage_is_reconciled_to_parent_budget_and_capped():
    child = deep_agent(
        model=ScriptedModel([ModelEvent(kind="text", text="child", input_tokens=3, output_tokens=3)]),
        budget=Budget(steps=5, tokens=100),
    )
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=4, tokens=10))
    delegated = child.as_tool(budget=Budget(steps=5, tokens=100), parent_ledger=parent.loop.ledger)

    envelope = await delegated.call(task="read")

    assert envelope["status"] == "success"
    assert parent.loop.ledger.usage.input_tokens == 3
    assert parent.loop.ledger.usage.output_tokens == 3
    assert parent.loop.ledger.steps <= parent.loop.ledger.budget.steps


@pytest.mark.asyncio
async def test_child_token_overrun_is_blocked_by_parent_remaining_budget():
    child = deep_agent(
        model=ScriptedModel([ModelEvent(kind="text", text="child", input_tokens=9, output_tokens=9)]),
        budget=Budget(steps=5, tokens=100),
    )
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=4, tokens=10))
    delegated = child.as_tool(budget=Budget(steps=5, tokens=100), parent_ledger=parent.loop.ledger)

    envelope = await delegated.call(task="read")

    assert envelope["status"] == "stopped"
    assert envelope["stop_reason"]["code"] == "tokens_exceeded"
    assert parent.loop.ledger.usage.input_tokens + parent.loop.ledger.usage.output_tokens <= 10


@pytest.mark.asyncio
async def test_child_write_approval_rejection_is_structured_and_parent_state_is_not_visible():
    writes: list[str] = []

    @tool(side_effect="write", requires_approval=True)
    async def write_value(value: str) -> str:
        writes.append(value)
        return value

    child_model = ScriptedModel([{"tool_call": {"name": "write_value", "arguments": {"value": "x"}}}])
    child = deep_agent(model=child_model, tools=[write_value], budget=Budget(steps=4))
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=4))
    delegated = child.as_tool(read_only=False, parent_ledger=parent.loop.ledger)

    envelope = await delegated.call(task="write")

    assert envelope["status"] == "denied"
    assert envelope["error"]["code"] == "approval_required"
    assert writes == []
    assert all("[loom:plan]" not in message["content"] for message in child_model.calls[0].messages)
