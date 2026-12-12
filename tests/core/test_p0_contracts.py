import asyncio

from loom import ScriptedModel, simple_agent, tool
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
            tools=[increment], journal=CoreJournal.restore(snapshot),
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
            tools=[publish], journal=CoreJournal.restore(journal.snapshot()),
        )
        result = await restored_agent.resume(token, approve=True)
        assert result.output == "continued"
        assert writes == ["v1"]
        assert [event["kind"] for event in restored_agent.loop.journal.events] == [
            "approval_pending", "tool_intent", "tool_outcome"
        ]

    asyncio.run(run())
