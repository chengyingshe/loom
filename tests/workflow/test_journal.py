import pytest

from loom.workflow import Journal, NodeBase, Runner, WorkflowSpec
from loom.workflow.state import build_state


def test_journal_replay_to_is_inclusive_and_fork_is_independent():
    journal = Journal()
    journal.append("node_started", activation_id="a")
    journal.pending("a", {"x": 1}, {"ok": True})
    journal.outcome("a", {"ok": True})
    journal.pending("b", {"x": 2}, {"ok": True})

    before = build_state(WorkflowSpec(name="state", entry="a", nodes=[NodeBase(id="a", type="rule")]), {"x": 0})
    journal.replay_to(before, 1)
    assert before.snapshot() == {"x": 1}

    child = journal.fork(at_seq=2)
    assert [event["kind"] for event in child.events] == [
        "node_started", "pending_writes", "fork"
    ]
    child.append("child_only")
    assert all(event["kind"] != "child_only" for event in journal.events)


def test_journal_replay_to_rejects_invalid_sequence():
    journal = Journal()
    with pytest.raises(ValueError):
        journal.replay_to(build_state(WorkflowSpec(name="state", entry="a", nodes=[NodeBase(id="a", type="rule")]), {}), 0)


@pytest.mark.asyncio
async def test_runner_replay_until_seq_only_applies_prefix():
    first = NodeBase(id="a", type="agent", config={"result": {"writes": {"x": 1}}})
    second = NodeBase(id="b", type="agent", config={"result": {"writes": {"y": 2}}})
    from loom.workflow import EdgeSpec
    workflow = WorkflowSpec(name="replay_prefix", entry="a", nodes=[first, second], edges=[EdgeSpec(source="a", target="b")])
    result = await Runner(workflow).run()
    replay = await Runner(workflow).replay(result.events, until_seq=1)
    assert replay.state == {"x": 1}
    replay = await Runner(workflow).replay(result.events, until_seq=len(result.events) - 1)
    assert replay.state == {"x": 1, "y": 2}
