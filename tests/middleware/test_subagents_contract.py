import pytest

from loom import Budget, ModelEvent, ScriptedModel, deep_agent, simple_agent, tool
from loom.core.loop import DeferredToolRequests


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
    parent = simple_agent(model=ScriptedModel([{"tool_call": {"name": delegated.name, "arguments": {"task": "write"}}}]), tools=[delegated], budget=Budget(steps=4))
    pending = await parent.run("delegate write")
    assert isinstance(pending, DeferredToolRequests)
    await pending.resume(pending.pause_token, approve=False, reason="parent denied")

    assert writes == []
    assert any("rejected" in str(message.get("content")) for message in parent.loop.messages)
    assert child_model.calls == []


@pytest.mark.asyncio
async def test_child_write_runs_after_parent_approval():
    writes: list[str] = []

    @tool(side_effect="write", requires_approval=True)
    async def write_value(value: str) -> str:
        writes.append(value)
        return value

    child = deep_agent(model=ScriptedModel([{"tool_call": {"name": "write_value", "arguments": {"value": "approved"}}}]), tools=[write_value], budget=Budget(steps=4))
    delegated = child.as_tool(read_only=False)
    parent = simple_agent(model=ScriptedModel([{"tool_call": {"name": delegated.name, "arguments": {"task": "write"}}}, "done"]), tools=[delegated], budget=Budget(steps=5))
    pending = await parent.run("delegate write")
    assert isinstance(pending, DeferredToolRequests)
    await pending.resume(pending.pause_token, approve=True)
    assert writes == ["approved"]


@pytest.mark.asyncio
async def test_child_does_not_inherit_parent_plan_or_memory_state():
    child_model = ScriptedModel(["child"])
    child = deep_agent(model=child_model, budget=Budget(steps=2))
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=2))
    parent.loop.messages.extend([
        {"role": "system", "content": '[loom:plan] {"title":"parent secret plan"}'},
        {"role": "system", "content": "[loom:memory] parent secret memory"},
    ])
    envelope = await child.as_tool(parent_ledger=parent.loop.ledger).call(task="isolated")
    assert envelope["status"] == "success"
    assert "parent secret plan" not in str(child_model.calls[0].messages)
    assert "parent secret memory" not in str(child_model.calls[0].messages)


@pytest.mark.asyncio
async def test_two_children_are_capped_by_parent_and_cost_is_reconciled():
    first = deep_agent(model=ScriptedModel([ModelEvent(kind="text", text="a", input_tokens=2, output_tokens=2)]))
    second = deep_agent(model=ScriptedModel([ModelEvent(kind="text", text="b", input_tokens=5, output_tokens=5)]))
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=6, tokens=8, cost=1.0))
    a = await first.as_tool(parent_ledger=parent.loop.ledger, budget=Budget(steps=2, tokens=8, cost=0.2)).call(task="a")
    b = await second.as_tool(parent_ledger=parent.loop.ledger, budget=Budget(steps=2, tokens=8, cost=0.2)).call(task="b")
    assert a["status"] == "success"
    assert b["status"] == "stopped"
    assert parent.loop.ledger.usage.input_tokens == 2
    assert parent.loop.ledger.usage.output_tokens == 2
    assert parent.loop.ledger.usage.cost == 0.0


@pytest.mark.asyncio
async def test_child_with_two_sequential_write_approvals_completes():
    writes: list[str] = []

    @tool(side_effect="write", requires_approval=True)
    async def write_value(value: str) -> str:
        writes.append(value)
        return value

    child = deep_agent(
        model=ScriptedModel([
            {"tool_call": {"name": "write_value", "arguments": {"value": "first"}}},
            {"tool_call": {"name": "write_value", "arguments": {"value": "second"}}},
            "child done",
        ]),
        tools=[write_value], budget=Budget(steps=6),
    )
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=6))
    delegated = child.as_tool(read_only=False, parent_ledger=parent.loop.ledger)
    parent_agent = simple_agent(
        model=ScriptedModel([{"tool_call": {"name": delegated.name, "arguments": {"task": "write twice"}}}, "done"]),
        tools=[delegated], budget=Budget(steps=5),
    )
    pending = await parent_agent.run("delegate writes")
    assert isinstance(pending, DeferredToolRequests)
    result = await pending.resume(pending.pause_token, approve=True)
    assert writes == ["first", "second"]
    assert result.output == "done"


@pytest.mark.asyncio
async def test_child_cost_reconcile_is_atomic_and_correctly_labeled():
    parent = deep_agent(model=ScriptedModel(["parent"]), budget=Budget(steps=10, tokens=1000, cost=1.0))
    first = deep_agent(model=ScriptedModel([ModelEvent(kind="text", text="a", cost=0.6)]))
    second = deep_agent(model=ScriptedModel([ModelEvent(kind="text", text="b", cost=0.6)]))
    a = await first.as_tool(parent_ledger=parent.loop.ledger, budget=Budget(steps=2, cost=0.6)).call(task="a")
    b = await second.as_tool(parent_ledger=parent.loop.ledger, budget=Budget(steps=2, cost=0.6)).call(task="b")
    assert a["status"] == "success"
    assert b["status"] == "stopped"
    assert b["stop_reason"]["code"] == "cost_exceeded"
    # Atomic: the rejected reconcile must not partially charge the parent.
    assert parent.loop.ledger.usage.cost == pytest.approx(0.6)
