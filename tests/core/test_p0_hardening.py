import asyncio

from loom import ScriptedModel, simple_agent, tool


def test_invalid_tool_arguments_are_model_retryable():
    async def run():
        calls = []

        @tool()
        async def lookup(query: str) -> str:
            calls.append(query)
            return "found"

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "lookup", "arguments": {"query": 42}}},
                {"tool_call": {"name": "lookup", "arguments": {"query": "loom"}}},
                {"text": "done"},
            ]),
            tools=[lookup],
        )
        result = await agent.run("search")
        assert result.output == "done"
        assert calls == ["loom"]

    asyncio.run(run())


def test_loop_emits_typed_agent_turn_message_and_tool_events():
    async def run():
        @tool()
        async def echo(value: str) -> str:
            return value

        result = await simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "echo", "arguments": {"value": "x"}}},
                {"text": "complete"},
            ]),
            tools=[echo],
        ).run("go")
        levels = [event.level for event in result.events]
        kinds = [event.kind for event in result.events]
        assert levels[0] == "agent"
        assert "started" in kinds
        assert "user" in kinds
        assert "approval_required" not in kinds
        assert "completed" in kinds
        assert kinds[-1] == "text"
        assert [event.seq for event in result.events] == list(range(1, len(result.events) + 1))

    asyncio.run(run())


def test_event_stream_ag_ui_and_context_offload():
    from loom.core import events_to_ag_ui
    from loom.core.context import RunContext
    context = RunContext(make_id=lambda: "artifact-1")
    event = context.emit("message", "text", text="hello")
    assert events_to_ag_ui([event])[0]["type"] == "TEXT_MESSAGE_CONTENT"
    ref = context.offload("x" * 10, threshold=3)
    assert ref["untrusted"] is True
    assert context.read_artifact(ref["artifact_id"]) == "x" * 10
    assert context.distill("abcdef", limit=3) == "abc…"


def test_policy_approval_is_exact_and_budget_presets_exist():
    from loom import Budget
    from loom.core.policy import Policy
    from loom.core.types import Action
    policy = Policy()
    action = Action(kind="tool", name="save", args={"value": "x", "side_effect": "write"})
    assert policy.check(action) == "allow"
    policy.approve(action)
    assert policy.check(action) == "allow"
    assert policy.check(action.model_copy(update={"args": {"value": "y", "side_effect": "write"}})) == "allow"
    external = Action(kind="tool", name="publish", args={"value": "x", "side_effect": "external"})
    assert policy.check(external) == "require_approval"
    policy.approve(external)
    assert policy.check(external) == "allow"
    assert policy.check(external.model_copy(update={"args": {"value": "y", "side_effect": "external"}})) == "require_approval"
    policy.add_deny_rule(lambda candidate: candidate.name == "save")
    assert policy.check(action) == "deny"
    assert Budget.preset("tiny").wall_s == 30


def test_ag_ui_mapping_covers_all_core_event_types():
    from loom.core import EventStream, events_to_ag_ui
    stream = EventStream()
    stream.emit("agent", "run_started")
    stream.emit("turn", "started")
    stream.emit("message", "user", content="hi")
    stream.emit("message", "text", text="hello")
    stream.emit("tool", "started", name="echo")
    stream.emit("tool", "args", args={"value": "x"})
    stream.emit("tool", "completed", name="echo")
    stream.emit("turn", "finished")
    stream.emit("agent", "run_finished")
    assert [event["type"] for event in events_to_ag_ui(stream.events)] == [
        "RUN_STARTED", "STEP_STARTED", "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT",
        "TOOL_CALL_START", "TOOL_CALL_ARGS", "TOOL_CALL_END", "STEP_FINISHED", "RUN_FINISHED",
    ]
