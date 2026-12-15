import pytest

from loom import Budget, ScriptedModel
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import debate_agent, plan_execute_agent, reflexion_agent


@pytest.mark.asyncio
async def test_plan_rejection_has_zero_side_effects():
    calls = []
    tool = Tool("write", "write", lambda value: calls.append(value), side_effect="write",
                requires_approval=True, schema={"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]})
    agent = plan_execute_agent(model=ScriptedModel([ModelEvent(kind="tool_call", tool_name="write", tool_args={"value": "x"})]),
                               tools=[tool], planner=lambda task: [{"id": "s1", "title": "write"}], approve_plan=lambda plan: False)
    result = await agent.run("task")
    assert calls == []
    assert result.output == "plan approval rejected"
    assert any(e["kind"] == "plan_approval" and not e["approved"] for e in agent.journal.events)


@pytest.mark.asyncio
async def test_reflexion_reflection_enters_next_model_request_and_stops_on_pass():
    verdicts = iter([(False, "include evidence"), (True, "good")])
    model = ScriptedModel(["draft", "revised"])
    agent = reflexion_agent(model=model, evaluator=lambda task, output: next(verdicts), max_retries=1)
    result = await agent.run("answer")
    assert result.output == "revised"
    assert "Previous reflection: include evidence" in model.calls[1].messages[-1]["content"]
    assert len([e for e in agent.journal.events if e["kind"] == "attempt"]) == 2


@pytest.mark.asyncio
async def test_reflexion_retry_budget_is_explicit():
    agent = reflexion_agent(model=ScriptedModel(["one", "two"]),
                            evaluator=lambda task, output: False, max_retries=1)
    result = await agent.run("answer")
    assert result.stop_reason.code == "reflexion_exhausted"
    assert len(agent.model.calls) == 2


@pytest.mark.asyncio
async def test_reflexion_total_token_budget_is_not_reset_between_retries():
    model = ScriptedModel([ModelEvent(kind="text", text="one", input_tokens=2),
                           ModelEvent(kind="text", text="two", input_tokens=2)])
    agent = reflexion_agent(model=model, budget=Budget(tokens=3),
                            evaluator=lambda task, output: False, max_retries=1)
    result = await agent.run("answer")
    assert result.stop_reason.code == "tokens_exceeded"
    assert len(agent.model.calls) == 2


@pytest.mark.asyncio
async def test_debate_round_limit_and_verdict_are_journaled():
    agent = debate_agent(model=ScriptedModel(["pro", "con", "ignored"]), perspectives=("pro", "con"),
                         max_rounds=1, judge=lambda task, views: "decision")
    result = await agent.run("question")
    assert result.output == "decision"
    assert len([e for e in agent.journal.events if e["kind"] == "viewpoint"]) == 2
    assert agent.journal.events[-1]["kind"] == "verdict"
