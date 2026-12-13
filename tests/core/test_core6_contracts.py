import asyncio

import pytest

from loom import ScriptedModel, simple_agent, tool
from loom.core import CoreJournal, DeferredRecoveryRequests


def _call(name, **arguments):
    return {"tool_call": {"name": name, "arguments": arguments}}


def test_live_rerun_reports_all_outcomes_equal_and_actually_executes_tools():
    async def run():
        calls = []

        @tool()
        async def lookup(key: str):
            calls.append(key)
            return {"value": key, "nested": {"ok": True}}

        agent = simple_agent(
            model=ScriptedModel([_call("lookup", key="x"), {"text": "done"}]),
            tools=[lookup],
        )
        await agent.run("lookup")
        report = await agent.live_rerun()

        assert report.equal
        assert len(report.comparisons) == 1
        assert report.comparisons[0].differences == ()
        assert calls == ["x", "x"]
        assert agent.loop.journal.events[-1]["kind"] == "live_rerun_comparison"

    asyncio.run(run())


def test_live_rerun_reports_call_and_field_level_outcome_differences():
    async def run():
        version = 1

        @tool()
        async def lookup(key: str):
            return {"key": key, "data": {"version": version, "new": version > 1}}

        agent = simple_agent(
            model=ScriptedModel([_call("lookup", key="x"), {"text": "done"}]),
            tools=[lookup],
        )
        await agent.run("lookup")
        version = 2
        report = await agent.live_rerun()

        assert not report.equal
        comparison = report.comparisons[0]
        assert comparison.call_id.startswith("lookup:")
        assert comparison.tool_name == "lookup"
        assert {(item.path, item.kind) for item in comparison.differences} == {
            ("$.data.version", "changed"),
            ("$.data.new", "changed"),
        }

    asyncio.run(run())


def test_live_rerun_exposes_tool_side_effect_state_difference_instead_of_replaying():
    async def run():
        state = []

        @tool(side_effect="write", idempotent=True)
        async def append(value: str):
            state.append(value)
            return {"writes": len(state)}

        agent = simple_agent(
            model=ScriptedModel([_call("append", value="x"), {"text": "done"}]),
            tools=[append],
        )
        await agent.run("append")
        report = await agent.live_rerun()

        assert state == ["x", "x"]
        assert not report.equal
        assert report.comparisons[0].differences[0].path == "$.writes"
        assert (report.comparisons[0].expected, report.comparisons[0].actual) == (
            {"writes": 1}, {"writes": 2},
        )

    asyncio.run(run())


@pytest.mark.parametrize(
    ("side_effect", "idempotent"),
    [("read", False), ("write", True)],
    ids=["read-auto-rerun", "idempotent-write-auto-rerun"],
)
def test_unfinished_intent_matrix_auto_reruns_safe_cells(side_effect, idempotent):
    async def run():
        calls = []

        @tool(side_effect=side_effect, idempotent=idempotent)
        async def operation(value: str):
            calls.append(value)
            return "completed"

        journal = CoreJournal()
        call_id = "operation:[('value', 'x')]"
        journal.intent(call_id, "operation", {"value": "x"}, side_effect)
        agent = simple_agent(
            model=ScriptedModel([_call("operation", value="x"), {"text": "done"}]),
            tools=[operation], journal=journal,
        )
        result = await agent.run("recover")

        assert result.output == "done"
        assert calls == ["x"]
        assert [event["kind"] for event in journal.events] == [
            "tool_intent", "tool_outcome",
        ]

    asyncio.run(run())


def test_unfinished_non_idempotent_write_waits_for_structured_human_confirmation():
    async def run():
        calls = []

        @tool(side_effect="write", idempotent=False)
        async def publish(value: str):
            calls.append(value)
            return "published"

        journal = CoreJournal()
        journal.intent("publish:[('value', 'x')]", "publish", {"value": "x"}, "write")
        agent = simple_agent(
            model=ScriptedModel([_call("publish", value="x"), {"text": "done"}]),
            tools=[publish], journal=journal,
        )
        paused = await agent.run("recover")

        assert isinstance(paused, DeferredRecoveryRequests)
        assert calls == []
        assert paused.requests[0].call_id == "publish:[('value', 'x')]"
        assert paused.requests[0].tool_name == "publish"
        assert '"value":"x"' in paused.requests[0].arguments_summary
        assert len(paused.requests[0].arguments_summary) <= 181

        result = await agent.resume(paused.pause_token, approve=True)
        assert result.output == "done"
        assert calls == ["x"]
        assert [event["kind"] for event in journal.events] == [
            "tool_intent", "recovery_confirmation_pending", "tool_outcome",
            "recovery_confirmation_resolved",
        ]

    asyncio.run(run())


def test_unfinished_non_idempotent_write_confirmation_resumes_across_instances():
    async def run():
        calls = []

        @tool(side_effect="write")
        async def publish(value: str):
            calls.append(value)
            return "published"

        journal = CoreJournal()
        journal.intent("publish:[('value', 'x')]", "publish", {"value": "x"}, "write")
        first = simple_agent(
            model=ScriptedModel([_call("publish", value="x")]),
            tools=[publish], journal=journal,
        )
        paused = await first.run("recover")
        restored = simple_agent(
            model=ScriptedModel([{"text": "restored"}]), tools=[publish],
            journal=CoreJournal.restore(journal.snapshot(), secret=journal.secret),
        )
        result = await restored.resume(paused.pause_token, approve=True)

        assert result.output == "restored"
        assert calls == ["x"]
        assert restored.loop.journal.pending_recoveries() == []

    asyncio.run(run())


def test_unfinished_non_idempotent_write_rejection_is_recorded_and_skipped():
    async def run():
        calls = []

        @tool(side_effect="write")
        async def publish(value: str):
            calls.append(value)
            return "published"

        journal = CoreJournal()
        journal.intent("publish:[('value', 'x')]", "publish", {"value": "x"}, "write")
        agent = simple_agent(
            model=ScriptedModel([_call("publish", value="x"), {"text": "continued"}]),
            tools=[publish], journal=journal,
        )
        paused = await agent.run("recover")
        result = await agent.resume(paused.pause_token, approve=False, reason="already applied")

        assert result.output == "continued"
        assert calls == []
        rejection = next(
            event for event in journal.events if event["kind"] == "tool_recovery_rejected"
        )
        assert journal.events[-1]["kind"] == "recovery_confirmation_resolved"
        assert rejection["call_id"] == "publish:[('value', 'x')]"
        assert rejection["reason"] == "already applied"

    asyncio.run(run())
