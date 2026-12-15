import subprocess
import sys
from pathlib import Path

import pytest

from loom import Budget, ScriptedModel
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import debate_agent, plan_execute_agent, reflexion_agent


def test_paradigm_example_runs_and_closes_plan():
    root = Path(__file__).parents[2]
    result = subprocess.run(
        [sys.executable, str(root / "examples" / "10_agent_paradigms.py")],
        cwd=root, capture_output=True, text=True, check=True,
    )
    assert "plan:" in result.stdout
    assert "completed" in result.stdout
    assert "reflexion:" in result.stdout
    assert "debate:" in result.stdout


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


@pytest.mark.asyncio
async def test_debate_later_round_receives_previous_viewpoints():
    model = ScriptedModel(["pro one", "con one", "pro two", "con two"])
    agent = debate_agent(model=model, perspectives=("pro", "con"), max_rounds=2)
    await agent.run("question")
    assert "pro one" in model.calls[2].messages[-1]["content"]
    assert "con one" in model.calls[3].messages[-1]["content"]


def test_plan_execute_factory_exposes_replanner_and_approval():
    replanner = lambda task, previous, feedback: [{"id": "s", "title": "retry"}]
    approve_replan = lambda plan: True
    agent = plan_execute_agent(
        model=ScriptedModel(["done"]), planner=lambda task: [{"id": "s", "title": task}],
        replanner=replanner, approve_replan=approve_replan,
    )
    assert agent.replanner is replanner
    assert agent.approve_replan is approve_replan
