import asyncio

from loom import Budget, ScriptedModel, simple_agent, tool
from loom.core import CoreJournal, DeferredToolRequests
from loom.core.model import ModelEvent


class BurstModel:
    """Return a fixed burst per turn, preserving the model protocol."""

    def __init__(self, turns):
        self.turns = list(turns)

    async def complete(self, request):
        for event in self.turns.pop(0):
            yield event


def test_steering_and_follow_up_queues_obey_read_write_barriers():
    async def run():
        seen = []

        @tool(side_effect="read")
        async def read(name: str) -> str:
            seen.append(f"read:{name}")
            await asyncio.sleep(0)
            return name

        @tool(side_effect="write")
        async def write(name: str) -> str:
            seen.append(f"write:{name}")
            return name

        model = BurstModel([
            [
                ModelEvent(kind="tool_call", tool_name="read", tool_args={"name": "r1"}),
                ModelEvent(kind="tool_call", tool_name="write", tool_args={"name": "w1"}),
            ],
            [ModelEvent(kind="text", text="done")],
        ])
        agent = simple_agent(model=model, tools=[read, write])
        await agent.loop.steer("urgent steering")
        await agent.loop.follow_up("follow-up after current turn")
        result = await agent.run("start")

        assert result.output == "done"
        assert seen == ["read:r1", "write:w1"]
        assert [m["content"] for m in model.turns] == []
        messages = agent.loop.messages
        assert messages[1]["content"] == "urgent steering"
        assert messages[-1]["content"] == "follow-up after current turn"

    asyncio.run(run())


def test_journal_intent_outcome_is_append_only_and_completed_write_is_not_replayed():
    async def run():
        writes = []

        @tool(side_effect="write")
        async def increment(key: str) -> str:
            writes.append(key)
            return f"counted:{key}"

        journal = CoreJournal()
        first = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "increment", "arguments": {"key": "job-1"}}},
                {"text": "done"},
            ]),
            tools=[increment], journal=journal,
        )
        assert (await first.run("increment")).output == "done"
        snapshot = journal.snapshot()
        assert [event["kind"] for event in snapshot] == ["tool_intent", "tool_outcome"]
        assert snapshot[0]["seq"] < snapshot[1]["seq"]

        recovered = simple_agent(
            model=ScriptedModel([{"text": "recovered"}]),
            tools=[increment], journal=CoreJournal.restore(snapshot, secret=journal.secret),
        )
        assert (await recovered.run("recover")).output == "recovered"
        assert writes == ["job-1"]
        assert [event["kind"] for event in recovered.loop.journal.events] == [
            "tool_intent", "tool_outcome"
        ]

    asyncio.run(run())


def test_structured_output_retries_independently_then_stops_structured():
    async def run():
        attempts = []

        def validate(text):
            attempts.append(text)
            if text != '{"ok": true}':
                raise ValueError("expected JSON object")
            return {"ok": True}

        successful = simple_agent(
            model=ScriptedModel([{"text": "bad"}, {"text": '{"ok": true}'}]),
            output_validator=validate,
        )
        result = await successful.run("return JSON")
        assert result.output == {"ok": True}
        assert attempts == ["bad", '{"ok": true}']

        failed = simple_agent(
            model=ScriptedModel([
                {"text": "bad-1"}, {"text": "bad-2"}, {"text": "bad-3"}
            ]),
            output_validator=lambda text: (_ for _ in ()).throw(ValueError(text)),
        )
        stopped = await failed.run("return JSON")
        assert stopped.stop_reason.code == "structured_output_invalid"
        assert stopped.stop_reason.message == "bad-3"

    asyncio.run(run())


def test_per_tool_wall_timeout_cancels_side_effect_and_stops_structured():
    async def run():
        started = asyncio.Event()
        finished = []

        @tool(side_effect="write")
        async def slow_write(value: str) -> str:
            started.set()
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                finished.append("cancelled")
                raise
            finished.append(value)
            return value

        agent = simple_agent(
            model=ScriptedModel([{"tool_call": {"name": "slow_write", "arguments": {"value": "x"}}}]),
            tools=[slow_write],
            budget=Budget(per_tool_wall_s=0.01),
        )
        result_task = asyncio.create_task(agent.run("write"))
        await started.wait()
        result = await result_task
        assert result.stop_reason.code == "tool_wall_time_exceeded"
        assert finished == ["cancelled"]
        assert not any(event["kind"] == "tool_outcome" for event in agent.loop.journal.events)

    asyncio.run(run())


def test_global_wall_timeout_cancels_slow_model_chain_structured():
    async def run():
        cancelled = []

        class SlowModel:
            async def complete(self, request):
                try:
                    await asyncio.sleep(60)
                except asyncio.CancelledError:
                    cancelled.append(True)
                    raise
                yield ModelEvent(kind="text", text="unreachable")

        result = await simple_agent(
            model=SlowModel(), budget=Budget(wall_s=0.01)
        ).run("wait")
        assert result.stop_reason.code == "wall_time_exceeded"
        assert cancelled == [True]

    asyncio.run(run())


def test_timeout_recovery_resumes_without_replaying_completed_journal_write():
    async def run():
        writes = []

        @tool(side_effect="write")
        async def write_once(value: str) -> str:
            writes.append(value)
            return "written"

        journal = CoreJournal()
        class ToolThenSlowModel:
            def __init__(self):
                self.turn = 0

            async def complete(self, request):
                self.turn += 1
                if self.turn == 1:
                    yield ModelEvent(kind="tool_call", tool_name="write_once", tool_args={"value": "x"})
                    return
                await asyncio.sleep(60)

        first = simple_agent(
            model=ToolThenSlowModel(),
            tools=[write_once], journal=journal, budget=Budget(wall_s=0.01),
        )
        stopped = await first.run("write")
        assert stopped.stop_reason.code == "wall_time_exceeded"

        recovered = simple_agent(
            model=ScriptedModel([{"tool_call": {"name": "write_once", "arguments": {"value": "x"}}}, {"text": "done"}]),
            tools=[write_once], journal=CoreJournal.restore(journal.snapshot(), secret=journal.secret),
        )
        result = await recovered.run("resume")
        assert result.output == "done"
        assert writes == ["x"]
        assert [event["kind"] for event in recovered.loop.journal.events] == ["tool_intent", "tool_outcome"]

    asyncio.run(run())


def test_deferred_pause_resumes_across_loop_instances_from_journal():
    async def run():
        writes = []

        @tool(side_effect="write", requires_approval=True)
        async def publish(value: str) -> str:
            writes.append(value)
            return "published"

        journal = CoreJournal()
        paused_agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "publish", "arguments": {"value": "v1"}}},
            ]),
            tools=[publish], journal=journal,
        )
        paused = await paused_agent.run("publish")
        assert isinstance(paused, DeferredToolRequests)
        token = paused.pause_token
        restored_agent = simple_agent(
            model=ScriptedModel([{"text": "continued"}]),
            tools=[publish], journal=CoreJournal.restore(journal.snapshot(), secret=journal.secret),
        )
        result = await restored_agent.resume(token, approve=True)
        assert result.output == "continued"
        assert writes == ["v1"]
        assert [event["kind"] for event in restored_agent.loop.journal.events] == [
            "approval_pending", "tool_intent", "tool_outcome"
        ]

    asyncio.run(run())


def test_tool_failure_is_structured_terminal_without_model_retry():
    async def run():
        calls = []

        @tool()
        async def broken(value: str) -> str:
            calls.append(value)
            raise RuntimeError("backend unavailable")

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "broken", "arguments": {"value": "x"}}},
                {"text": "must not continue"},
            ]),
            tools=[broken],
        )
        result = await agent.run("run it")
        assert result.stop_reason.code == "tool_failed"
        assert "broken" in result.output
        assert calls == ["x"]
        assert [event["kind"] for event in agent.loop.journal.events] == [
            "tool_intent", "tool_failure"
        ]

    asyncio.run(run())


def test_per_tool_max_calls_is_enforced_as_structured_budget_stop():
    async def run():
        calls = []

        @tool()
        async def ping(value: str) -> str:
            calls.append(value)
            return value

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "ping", "arguments": {"value": "one"}}},
                {"tool_call": {"name": "ping", "arguments": {"value": "two"}}},
            ]),
            tools=[ping],
            budget=Budget(per_tool=1),
        )
        result = await agent.run("ping twice")
        assert result.stop_reason.code == "tool_calls_exceeded"
        assert calls == ["one"]

    asyncio.run(run())


def test_journal_fork_is_independent_and_reuses_completed_tool_outcome():
    async def run():
        writes = []

        @tool(side_effect="write")
        async def write_once(value: str) -> str:
            writes.append(value)
            return f"written:{value}"

        parent = CoreJournal()
        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "write_once", "arguments": {"value": "x"}}},
                {"text": "parent done"},
            ]),
            tools=[write_once], journal=parent,
        )
        assert (await agent.run("write")).output == "parent done"
        child = parent.fork()
        child_agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "write_once", "arguments": {"value": "x"}}},
                {"text": "child done"},
            ]),
            tools=[write_once], journal=child,
        )
        assert (await child_agent.run("replay")).output == "child done"
        assert writes == ["x"]
        assert len(parent.events) == 2
        assert len(child.events) == 3
        child.append("branch_only", value="child")
        assert all(event["kind"] != "branch_only" for event in parent.events)

    asyncio.run(run())


def test_signed_token_accepts_valid_payload_and_rejects_tampering():
    journal = CoreJournal(secret=b"test-secret")
    token = journal.issue_token("approval:run-1")
    assert journal.verify_token(token)
    assert not journal.verify_token(token.replace("run-1", "run-2"))
    assert not journal.verify_token(token + "x")
    assert not journal.verify_token("not-a-signed-token")


def test_tool_contract_max_calls_is_enforced_without_budget():
    async def run():
        calls = []

        @tool(max_calls=1)
        async def ping(value: str) -> str:
            calls.append(value)
            return value

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "ping", "arguments": {"value": "one"}}},
                {"tool_call": {"name": "ping", "arguments": {"value": "two"}}},
            ]),
            tools=[ping],
        )
        result = await agent.run("ping twice")
        assert result.stop_reason.code == "tool_calls_exceeded"
        assert calls == ["one"]

    asyncio.run(run())


def test_tool_contract_max_calls_tighter_than_budget_wins():
    async def run():
        calls = []

        @tool(max_calls=2)
        async def ping(value: str) -> str:
            calls.append(value)
            return value

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "ping", "arguments": {"value": "one"}}},
                {"tool_call": {"name": "ping", "arguments": {"value": "two"}}},
                {"tool_call": {"name": "ping", "arguments": {"value": "three"}}},
            ]),
            tools=[ping],
            budget=Budget(per_tool=5),
        )
        result = await agent.run("ping thrice")
        assert result.stop_reason.code == "tool_calls_exceeded"
        assert calls == ["one", "two"]

    asyncio.run(run())


def test_tool_contract_max_calls_must_be_positive():
    import pytest

    with pytest.raises(ValueError, match="max_calls"):
        @tool(max_calls=0)
        async def ping(value: str) -> str:
            return value
