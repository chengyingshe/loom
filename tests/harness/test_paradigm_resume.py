import pytest

from loom import Budget, ScriptedModel
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import debate_agent, plan_execute_agent, react_agent, reflexion_agent


def _call(name, arguments):
    return ModelEvent(kind="tool_call", tool_name=name, tool_args=arguments)


def _approved_write(calls):
    def mutate(value: str):
        calls.append(value)
        return "changed"

    return Tool(
        "mutate", "mutate", mutate, side_effect="write", requires_approval=True,
        schema={"type": "object", "properties": {"value": {"type": "string"}}, "required": ["value"]},
    )


@pytest.mark.asyncio
async def test_react_resume_executes_approved_tool_once_and_finishes():
    calls = []
    agent = react_agent(
        model=ScriptedModel([_call("mutate", {"value": "x"}), "done"]),
        tools=[_approved_write(calls)], budget=Budget(steps=5),
    )

    paused = await agent.run("write")
    result = await agent.resume(paused.pause_token, approve=True)

    assert calls == ["x"]
    assert result.output == "done"
    assert result.stop_reason is None


@pytest.mark.asyncio
async def test_plan_execute_resume_closes_execution_and_step():
    calls = []
    model = ScriptedModel([
        _call("mutate", {"value": "x"}),
        _call("update_step", {"step_id": "a", "status": "completed"}),
        "done",
    ])
    agent = plan_execute_agent(
        model=model, tools=[_approved_write(calls)], budget=Budget(steps=10),
        planner=lambda task: [{"id": "a", "title": "A"}],
        approve_plan=lambda plan: True,
    )

    paused = await agent.run("execute")
    result = await agent.resume(paused.pause_token, approve=True)

    assert result.output == "done"
    assert calls == ["x"]
    assert agent.plan.steps[0].status == "completed"
    finished = [e for e in agent.journal.events if e["kind"] == "plan_execution_finished"]
    assert len(finished) == 1
    assert finished[0]["progressed"] is True
    assert finished[0]["steps"][0]["status"] == "completed"
    assert model.calls[-1].messages[0]["content"].startswith("[loom:plan]")


@pytest.mark.asyncio
async def test_reflexion_resume_evaluates_paused_attempt_and_retries():
    calls = []
    evaluations = []

    def evaluate(prompt, output):
        evaluations.append((prompt, output))
        return len(evaluations) == 2, "revise" if len(evaluations) == 1 else ""

    model = ScriptedModel([_call("mutate", {"value": "x"}), "bad", "good"])
    agent = reflexion_agent(
        model=model, tools=[_approved_write(calls)], budget=Budget(steps=10),
        evaluator=evaluate, max_retries=2,
    )

    paused = await agent.run("answer")
    result = await agent.resume(paused.pause_token, approve=True)

    assert calls == ["x"]
    assert [output for _, output in evaluations] == ["bad", "good"]
    assert result.output == "good"
    assert [e["kind"] for e in agent.journal.events].count("reflection") == 1
    assert "Previous reflection: revise" in model.calls[-1].messages[-1]["content"]
    assert [e["attempt"] for e in agent.journal.events if e["kind"] == "evaluation"] == [0, 1]
    assert result.stop_reason is None


@pytest.mark.asyncio
async def test_debate_resume_records_viewpoints_and_judges_all_views():
    calls = []
    judged = []

    def judge(prompt, views):
        judged.append((prompt, list(views)))
        return "verdict"

    model = ScriptedModel([_call("mutate", {"value": "x"}), "pro view", "con view"])
    agent = debate_agent(
        model=model, tools=[_approved_write(calls)], budget=Budget(steps=10),
        perspectives=("pro", "con"), judge=judge, max_rounds=1,
    )

    paused = await agent.run("question")
    result = await agent.resume(paused.pause_token, approve=True)

    assert calls == ["x"]
    assert result.output == "verdict"
    assert judged == [("question", ["pro view", "con view"])]
    assert [e["text"] for e in agent.journal.events if e["kind"] == "viewpoint"] == [
        "pro view", "con view"
    ]
    assert any(e["kind"] == "verdict" for e in agent.journal.events)
    assert result.stop_reason is None
    assert model.calls[-1].messages[-1]["content"].endswith("pro view")


@pytest.mark.asyncio
async def test_plan_execute_can_resume_two_approval_pauses_without_repeating_side_effects():
    calls = []
    model = ScriptedModel([
        _call("mutate", {"value": "first"}),
        _call("mutate", {"value": "second"}),
        _call("update_step", {"step_id": "a", "status": "completed"}),
        "done",
    ])
    agent = plan_execute_agent(
        model=model, tools=[_approved_write(calls)], budget=Budget(steps=10),
        planner=lambda task: [{"id": "a", "title": "A"}],
        approve_plan=lambda plan: True,
    )

    first = await agent.run("two writes")
    second = await agent.resume(first.pause_token, approve=True)
    result = await agent.resume(second.pause_token, approve=True)

    assert calls == ["first", "second"]
    assert result.output == "done"
    assert [e["kind"] for e in agent.journal.events].count("plan_execution_finished") == 1


@pytest.mark.asyncio
async def test_plan_execute_resume_replan_pause_keeps_new_continuation_state():
    calls = []
    model = ScriptedModel([
        _call("mutate", {"value": "r1"}),
        "stuck-no-step-done",
        _call("mutate", {"value": "r2"}),
        _call("update_step", {"step_id": "b", "status": "completed"}),
        "replan-final",
    ])
    agent = plan_execute_agent(
        model=model, tools=[_approved_write(calls)], budget=Budget(steps=20),
        planner=lambda task: [{"id": "a", "title": "A"}],
        replanner=lambda task, previous, feedback: [{"id": "b", "title": "B"}],
        approve_plan=lambda plan: True, max_replans=1,
    )

    first = await agent.run("replan after pause")
    second = await agent.resume(first.pause_token, approve=True)
    result = await agent.resume(second.pause_token, approve=True)

    assert calls == ["r1", "r2"]
    assert result.output == "replan-final"
    assert agent.plan.steps[0].id == "b"
    assert agent.plan.steps[0].status == "completed"
    assert [e["kind"] for e in agent.journal.events].count("plan_execution_finished") == 2


@pytest.mark.asyncio
async def test_plan_execute_rejected_resume_has_explicit_stop_and_no_side_effect():
    calls = []
    agent = plan_execute_agent(
        model=ScriptedModel([_call("mutate", {"value": "x"}), "not executed"]),
        tools=[_approved_write(calls)], budget=Budget(steps=10),
        planner=lambda task: [{"id": "a", "title": "A"}],
        approve_plan=lambda plan: True, max_replans=0,
    )

    paused = await agent.run("reject")
    result = await agent.resume(paused.pause_token, approve=False, reason="no")

    assert calls == []
    assert result.stop_reason is not None
    assert result.stop_reason.code == "replan_exhausted"
    assert any(e["kind"] == "replan_exhausted" for e in agent.journal.events)
    assert [e["kind"] for e in agent.journal.events].count("tool_outcome") == 0


@pytest.mark.asyncio
async def test_reflexion_rejected_resume_uses_remaining_attempts_then_stops():
    calls = []
    evaluations = []

    def evaluate(prompt, output):
        evaluations.append(output)
        return False, "revise"

    agent = reflexion_agent(
        model=ScriptedModel([_call("mutate", {"value": "x"}), "bad", "still bad"]),
        tools=[_approved_write(calls)], budget=Budget(steps=10),
        evaluator=evaluate, max_retries=1,
    )

    paused = await agent.run("reject")
    result = await agent.resume(paused.pause_token, approve=False, reason="no")

    assert calls == []
    assert result.stop_reason.code == "reflexion_exhausted"
    assert [e["kind"] for e in agent.journal.events].count("evaluation") == 2
    assert any(e["kind"] == "reflexion_exhausted" for e in agent.journal.events)


@pytest.mark.asyncio
async def test_paradigm_resume_without_pending_pause_is_explicit_error():
    agent = react_agent(model=ScriptedModel(["done"]), budget=Budget(steps=2))
    result = await agent.run("finish")

    assert result.output == "done"
    with pytest.raises(RuntimeError, match="no paradigm pause is pending"):
        await agent.resume("not-a-token", approve=True)


@pytest.mark.asyncio
async def test_repeated_resume_token_does_not_reexecute_tool():
    calls = []
    agent = react_agent(
        model=ScriptedModel([_call("mutate", {"value": "x"}), "done"]),
        tools=[_approved_write(calls)], budget=Budget(steps=5),
    )
    paused = await agent.run("write")
    result = await agent.resume(paused.pause_token, approve=True)
    assert result.output == "done"

    with pytest.raises(RuntimeError, match="no paradigm pause is pending"):
        await agent.resume(paused.pause_token, approve=True)
    assert calls == ["x"]


@pytest.mark.asyncio
async def test_mismatched_resume_token_is_rejected_without_side_effect():
    calls = []
    agent = react_agent(
        model=ScriptedModel([_call("mutate", {"value": "x"}), "done"]),
        tools=[_approved_write(calls)], budget=Budget(steps=5),
    )
    await agent.run("write")

    with pytest.raises(ValueError, match="pause token does not match"):
        await agent.resume("wrong-token", approve=True)
    assert calls == []
