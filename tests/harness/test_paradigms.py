import pytest

from loom import Budget, ScriptedModel
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import react_agent


@pytest.mark.asyncio
async def test_react_records_thought_action_observation_in_order():
    seen = []

    async def lookup(query: str):
        seen.append(query)
        return {"answer": "42"}

    tool = Tool("lookup", "lookup", lookup, schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]})
    model = ScriptedModel([
        ModelEvent(kind="tool_call", tool_name="lookup", tool_args={"query": "meaning"}),
        "final answer",
    ])
    agent = react_agent(model=model, tools=[tool], budget=Budget(steps=4), max_steps=4)
    result = await agent.run("answer this")

    assert result.output == "final answer"
    assert seen == ["meaning"]
    kinds = [event["kind"] for event in agent.journal.events]
    assert kinds[:4] == ["thought", "action", "tool_intent", "tool_outcome"]
    assert "observation" in kinds
    assert result.paradigm_events == agent.journal.events


@pytest.mark.asyncio
async def test_react_max_steps_is_explicit_and_hard():
    async def ping():
        return "pong"

    tool = Tool("ping", "ping", ping, schema={"type": "object", "properties": {}, "required": []})
    model = ScriptedModel([ModelEvent(kind="tool_call", tool_name="ping", tool_args={}), "late answer"])
    agent = react_agent(model=model, tools=[tool], budget=Budget(steps=2), max_steps=1)
    result = await agent.run("stop quickly")
    assert result.stop_reason is not None
    assert result.stop_reason.code == "steps_exceeded"


@pytest.mark.asyncio
async def test_react_approval_pause_does_not_execute_side_effect():
    calls = []

    def mutate(value: str):
        calls.append(value)
        return "changed"

    tool = Tool("mutate", "mutate", mutate, side_effect="write", requires_approval=True,
                schema={"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]})
    model = ScriptedModel([ModelEvent(kind="tool_call", tool_name="mutate", tool_args={"value": "x"})])
    agent = react_agent(model=model, tools=[tool], budget=Budget(steps=3))
    paused = await agent.run("do it")
    assert hasattr(paused, "pause_token")
    assert calls == []
    assert any(event["kind"] == "approval_pending" for event in agent.journal.events)
