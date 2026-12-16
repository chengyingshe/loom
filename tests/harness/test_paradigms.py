import pytest

from loom import Budget, ScriptedModel
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import plan_execute_agent, react_agent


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


def _call(name, arguments):
    return ModelEvent(kind="tool_call", tool_name=name, tool_args=arguments)


MAX_REPLANS = 2
BLOCK_A = {"tool_call": {"name": "update_step", "arguments": {"step_id": "a", "status": "blocked"}}}


def _block(n: int) -> dict:
    """A blocked update that is distinct per attempt.

    ``AgentLoop`` dedupes tool calls by ``(name, args)`` against the shared,
    append-only journal, so an *identical* retry is served from the first
    execution's cached outcome and never re-runs the tool.  Real retries
    therefore differ (here by ``detail``); identical calls are covered
    explicitly in ``test_plan_execute_identical_retry_uses_cached_outcome``.
    """
    return {"tool_call": {"name": "update_step",
                          "arguments": {"step_id": "a", "status": "blocked", "detail": f"try {n}"}}}


def _plan_agent(model, **kwargs):
    """Build a plan-execute agent whose planner always returns a single step ``a``."""
    options = {"budget": Budget(steps=40), "approve_plan": lambda plan: True,
               "planner": lambda task: [{"id": "a", "title": "A"}]}
    options.update(kwargs)
    return plan_execute_agent(model=model, **options)


@pytest.mark.asyncio
async def test_plan_execute_rejection_has_zero_tool_side_effects():
    calls = []

    def mutate(value: str):
        calls.append(value)
        return "changed"

    tool = Tool("mutate", "mutate", mutate, side_effect="write",
                schema={"type": "object", "properties": {"value": {"type": "string"}},
                        "required": ["value"]})
    model = ScriptedModel([_call("mutate", {"value": "x"})])
    agent = plan_execute_agent(
        model=model, tools=[tool], budget=Budget(steps=5),
        planner=lambda task: [{"id": "t", "title": task}],
        approve_plan=lambda plan: False,
    )

    result = await agent.run("do it")

    assert result.stop_reason.code == "plan_rejected"
    assert "rejected" in result.output
    assert calls == [], "a rejected plan must not run any tool"
    assert model.calls == [], "a rejected plan must not even call the model"
    kinds = [event["kind"] for event in agent.journal.events]
    assert kinds[:3] == ["plan_execute_started", "plan_created", "plan_approval"]
    assert [kind for kind in kinds if kind.startswith("tool_")] == []
    approval = next(event for event in agent.journal.events if event["kind"] == "plan_approval")
    assert approval["approved"] is False
    assert result.paradigm_events == agent.journal.events


@pytest.mark.asyncio
async def test_plan_execute_approval_gates_then_tracks_step_status():
    plans = []

    def approve(plan):
        plans.append(plan.dump())
        return True

    model = ScriptedModel([
        _call("update_step", {"step_id": "a", "status": "in_progress"}),
        _call("update_step", {"step_id": "a", "status": "completed"}),
        _call("update_step", {"step_id": "b", "status": "completed"}),
        "all done",
    ])
    agent = plan_execute_agent(
        model=model, budget=Budget(steps=20), approve_plan=approve, max_replans=0,
        planner=lambda task: [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}],
    )

    result = await agent.run("two steps")

    assert result.output == "all done"
    assert result.stop_reason is None
    assert len(plans) == 1
    assert [step["id"] for step in plans[0]["steps"]] == ["a", "b"]
    assert plans[0]["version"] == 1
    assert {step.id: step.status for step in agent.plan.steps} == {
        "a": "completed", "b": "completed"}
    kinds = [event["kind"] for event in agent.journal.events]
    assert kinds.index("plan_approval") < kinds.index("plan_execution_started")
    assert kinds.count("plan_step_updated") == 3
    finished = next(event for event in agent.journal.events
                    if event["kind"] == "plan_execution_finished")
    assert finished["progressed"] is True
    assert [step["status"] for step in finished["steps"]] == ["completed", "completed"]
    assert result.paradigm_events == agent.journal.events


@pytest.mark.asyncio
async def test_plan_execute_blocked_step_replans_and_finishes():
    replans = []
    model = ScriptedModel([
        BLOCK_A, "a blocked",
        _call("update_step", {"step_id": "a", "status": "completed"}), "recovered",
    ])

    def replanner(task, previous, feedback):
        replans.append((previous, feedback))
        return [{"id": "a", "title": "A retry"}]

    agent = _plan_agent(model, max_replans=1)
    agent.replanner = replanner

    result = await agent.run("blocked first")

    assert result.output == "recovered"
    assert result.stop_reason is None
    assert agent.replans == 1
    assert agent.executions == 2
    assert len(replans) == 1
    previous, feedback = replans[0]
    assert previous["steps"][0]["status"] == "blocked"
    assert feedback == "a blocked"
    assert {step.id: step.status for step in agent.plan.steps} == {"a": "completed"}

    kinds = [event["kind"] for event in agent.journal.events]
    assert kinds.count("plan_created") == 2
    assert kinds.count("plan_replanned") == 1
    assert kinds.count("plan_execution_started") == 2
    versions = [event["version"] for event in agent.journal.events
                if event["kind"] == "plan_approval"]
    assert len(versions) == 2 and versions[0] == 1 and versions[1] > versions[0]
    assert result.paradigm_events == agent.journal.events


@pytest.mark.asyncio
async def test_plan_execute_replans_are_bounded_and_stop_explicitly():
    replans = []
    attempts = [x for n in range(MAX_REPLANS + 2) for x in (_block(n), f"still blocked {n}")]
    model = ScriptedModel(attempts)

    def replanner(task, previous, feedback):
        replans.append(previous["version"])
        return [{"id": "a", "title": "A again"}]

    agent = _plan_agent(model, max_replans=MAX_REPLANS)
    agent.replanner = replanner

    result = await agent.run("always blocked")

    assert result.stop_reason is not None
    assert result.stop_reason.code == "replan_exhausted"
    assert agent.replans == MAX_REPLANS
    assert len(replans) == MAX_REPLANS
    assert replans == sorted(replans)
    kinds = [event["kind"] for event in agent.journal.events]
    assert kinds.count("replan_exhausted") == 1
    assert kinds.count("plan_execution_started") <= MAX_REPLANS + 1


@pytest.mark.asyncio
async def test_plan_execute_zero_replans_stops_when_blocked():
    agent = _plan_agent(ScriptedModel([BLOCK_A, "blocked"]), max_replans=0)

    result = await agent.run("blocked")

    assert result.stop_reason.code == "replan_exhausted"
    assert agent.replans == 0
    assert agent.executions == 1
    assert [step.status for step in agent.plan.steps] == ["blocked"]


@pytest.mark.asyncio
async def test_plan_execute_rejects_invalid_plans_without_running_model():
    model = ScriptedModel(["never used"])
    seen = []

    def planner(task):
        seen.append(task)
        return [{"title": "missing id"}]

    agent = plan_execute_agent(model=model, budget=Budget(steps=5), planner=planner)

    result = await agent.run("bad plan")

    assert result.stop_reason.code == "plan_rejected"
    assert seen == ["bad plan"]
    assert model.calls == []
    assert any(event["kind"] == "plan_rejected" for event in agent.journal.events)


@pytest.mark.asyncio
async def test_plan_execute_rejected_replan_stops_without_second_execution():
    approvals = []

    def approve(plan):
        approvals.append(plan.version)
        return len(approvals) == 1

    agent = _plan_agent(ScriptedModel([BLOCK_A, "blocked"]), max_replans=2, approve_plan=approve)

    result = await agent.run("blocked then rejected")

    assert result.stop_reason.code == "plan_rejected"
    assert len(approvals) == 2 and approvals[1] > approvals[0]
    assert agent.executions == 1
    assert agent.replans == 1


@pytest.mark.asyncio
async def test_plan_execute_shares_journal_and_ledger_and_honours_tool_approval():
    calls = []

    def mutate(value: str):
        calls.append(value)
        return "changed"

    tool = Tool("mutate", "mutate", mutate, side_effect="write", requires_approval=True,
                schema={"type": "object", "properties": {"value": {"type": "string"}},
                        "required": ["value"]})
    model = ScriptedModel([_call("mutate", {"value": "x"}), "finished", "finished"])
    agent = _plan_agent(model, tools=[tool], budget=Budget(steps=10))

    paused = await agent.run("write something")

    assert hasattr(paused, "pause_token"), "a gated tool must surface a resumable pause"
    assert calls == []
    kinds = [event["kind"] for event in agent.journal.events]
    assert "plan_approval" in kinds
    assert "approval_pending" in kinds
    assert "plan_execution_paused" in kinds
    assert agent.planning.journal is agent.journal, "plan and loop share one journal"

    result = await agent.resume(paused.pause_token, approve=True)

    from loom.core.loop import LoopResult
    assert isinstance(result, LoopResult)
    assert calls == ["x"]
    assert result.output == "finished"
    assert result.usage is agent.ledger.usage, "plan and execution share one ledger"
    assert result.paradigm_events == agent.journal.events


@pytest.mark.asyncio
async def test_plan_execute_identical_retry_uses_cached_outcome():
    """Document why retries must vary their arguments.

    The shared journal is append-only and ``AgentLoop`` keys outcomes by
    ``(tool_name, args)``, so an identical repeat of ``update_step`` is served
    from the first execution's cached result and never re-runs.  The preset
    still reports the plan honestly: the step never advanced, so the run ends
    in ``replan_exhausted`` rather than claiming success.
    """
    agent = _plan_agent(ScriptedModel([BLOCK_A, "blocked", BLOCK_A, "blocked"]), max_replans=1)

    result = await agent.run("blocked twice identically")

    intents = [event for event in agent.journal.events if event["kind"] == "tool_intent"]
    assert len(intents) == 1, "an identical call must not be re-executed"
    assert result.stop_reason.code == "replan_exhausted"
    assert [step.status for step in agent.plan.steps] == ["pending"]
    stalled = [event for event in agent.journal.events
               if event["kind"] == "plan_execution_finished"]
    assert stalled[-1]["progressed"] is False
