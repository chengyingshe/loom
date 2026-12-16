import pytest

from loom import ScriptedModel, simple_agent
from loom.workflow import (
    BudgetSpec,
    EdgeSpec,
    FileCheckpointStore,
    MemoryCheckpointStore,
    NodeBase,
    Runner,
    WorkflowSpec,
)


def spec(nodes, edges=(), budget=None, state=None):
    return WorkflowSpec(name="runner_test", entry=nodes[0].id, nodes=nodes,
                        edges=list(edges), budget=budget, state=state or {})

@pytest.mark.asyncio
@pytest.mark.parametrize(("join", "quorum", "branch_count", "expected"), [("all", None, 3, True), ("any", None, 3, True), ("quorum", 2, 3, True), ("quorum", 3, 2, False)])
async def test_join_modes(join, quorum, branch_count, expected):
    branches = [NodeBase(id=f"b{i}", type="rule") for i in range(branch_count)]
    j = NodeBase(id="join", type="parallel", config={"_join": "join", "join": join, "quorum": quorum})
    edges = [EdgeSpec(source=b.id, target="join") for b in branches]
    result = await Runner(spec(branches + [j], edges)).run()
    assert ("join" in result.outputs) is expected
    assert result.status == ("completed" if expected else "failed")

@pytest.mark.asyncio
async def test_any_join_cancels_unfinished_branches():
    calls = []
    nodes = [NodeBase(id="a", type="agent"), NodeBase(id="b", type="agent"),
             NodeBase(id="join", type="parallel", config={"_join": "join", "join": "any"})]
    edges = [EdgeSpec(source="a", target="join"), EdgeSpec(source="b", target="join")]
    def execute(node, state, inputs):
        calls.append(node.id)
        return {"ok": True}
    result = await Runner(spec(nodes, edges), executor=execute).run()
    assert result.status == "completed"
    assert calls == ["a", "join"]
    assert result.outputs["b"] == {"cancelled": True}
    assert any(event["kind"] == "node_cancelled" and event["node_id"] == "b" for event in result.events)

@pytest.mark.asyncio
async def test_quorum_cancels_unfinished_and_skipped_branch_counts_as_terminal():
    nodes = [NodeBase(id="a", type="rule", when="False"), NodeBase(id="b", type="rule"),
             NodeBase(id="c", type="rule"), NodeBase(id="join", type="parallel", config={"_join": "join", "join": "quorum", "quorum": 2}),
             NodeBase(id="done", type="rule", config={"expr": True})]
    edges = [EdgeSpec(source="a", target="join"), EdgeSpec(source="b", target="join"), EdgeSpec(source="c", target="join"), EdgeSpec(source="join", target="done")]
    result = await Runner(spec(nodes, edges)).run()
    assert result.status == "completed"
    assert result.outputs["a"] == {"skipped": True}
    assert result.outputs["c"] == {"cancelled": True}
    assert result.outputs["done"]["value"] is True

@pytest.mark.asyncio
async def test_retry_edge_restarts_completed_downstream_and_checkpoint_keeps_counts():
    store = MemoryCheckpointStore()
    calls = []
    nodes = [NodeBase(id="work", type="agent", config={"result": {"writes": {"work": 1}}}), NodeBase(id="gate", type="gate", config={"checks": [{"expr": False}], "on_fail": "retry", "max_retries": 1}), NodeBase(id="down", type="agent", config={"result": {"writes": {"down": 1}}})]
    edges = [EdgeSpec(source="work", target="gate"), EdgeSpec(source="gate", target="work", kind="retry"), EdgeSpec(source="gate", target="down"), EdgeSpec(source="down", target="gate", kind="retry")]
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "gate" and calls.count("gate") == 1:
            return {"retry_requested": True, "max_retries": 1}
        return {"writes": {node.id: 1}} if node.id != "gate" else {}
    result = await Runner(spec(nodes, edges), store, execute).run(run_id="retry")
    assert result.status == "completed"
    assert [event["attempt"] for event in result.events if event["kind"] == "node_retry"] == [1]
    assert calls == ["work", "gate", "work", "gate", "down"]


@pytest.mark.asyncio
async def test_forced_ready_retry_checkpoint_is_honored_on_resume():
    store = MemoryCheckpointStore()
    calls = []
    nodes = [NodeBase(id="work", type="agent"), NodeBase(id="gate", type="gate", config={"on_fail": "retry", "max_retries": 1}), NodeBase(id="done", type="agent")]
    edges = [EdgeSpec(source="work", target="gate"), EdgeSpec(source="gate", target="work", kind="retry"), EdgeSpec(source="gate", target="done")]
    workflow = spec(nodes, edges)
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "gate":
            return {"retry_requested": True, "max_retries": 1} if calls.count("gate") == 1 else {"passed": True}
        return {"writes": {node.id: 1}}
    original_save = store.save
    crashed = {"value": False}
    def crash_once(run_id, snapshot):
        original_save(run_id, snapshot)
        if not crashed["value"] and snapshot.get("forced_ready"):
            crashed["value"] = True
            raise RuntimeError("crash after retry checkpoint")
    store.save = crash_once
    with pytest.raises(RuntimeError):
        await Runner(workflow, store, execute).run(run_id="retry-crash")
    store.save = original_save
    resumed = await Runner(workflow, store, execute).run(run_id="retry-crash")
    assert resumed.status == "completed"
    assert calls[:2] == ["work", "gate"]
    assert calls.count("work") == 2


@pytest.mark.asyncio
async def test_stopped_child_workflow_propagates_budget_exceeded():
    child = WorkflowSpec(name="child-stop", entry="one", nodes=[NodeBase(id="one", type="agent")], budget=BudgetSpec(max_steps=1))
    parent = WorkflowSpec(name="parent-stop", entry="child", nodes=[NodeBase(id="child", type="subworkflow", config={"spec_ref": child.model_dump()})])
    result = await Runner(parent, executor=lambda *args: {"usage": {"steps": 2}}).run()
    assert result.status == "stopped"
    assert any(event["kind"] == "budget_exceeded" for event in result.events)

@pytest.mark.asyncio
async def test_gate_retry_edge_rewinds_to_target_and_respects_limit():
    calls = []
    nodes = [NodeBase(id="work", type="agent"),
             NodeBase(id="gate", type="gate", config={"checks": [{"expr": False}], "on_fail": "retry", "max_retries": 2, "fallback": {"safe": True}}),
             NodeBase(id="done", type="rule", config={"expr": True})]
    edges = [EdgeSpec(source="work", target="gate"), EdgeSpec(source="gate", target="work", kind="retry"), EdgeSpec(source="gate", target="done")]
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "work":
            return {"ok": True}
        if node.id == "gate":
            return {"retry_requested": True, "max_retries": 2, "fallback": {"safe": True}}
        return {}
    result = await Runner(spec(nodes, edges), executor=execute).run()
    assert result.status == "completed"
    assert calls == ["work", "gate", "work", "gate", "work", "gate", "done"]
    assert result.outputs["gate"] == {"safe": True}
    assert [event["attempt"] for event in result.events if event["kind"] == "node_retry"] == [1, 2]

@pytest.mark.asyncio
async def test_skipped_node_propagates_completion_to_downstream():
    nodes = [NodeBase(id="skip", type="rule", when="False"),
             NodeBase(id="next", type="rule", config={"expr": True})]
    result = await Runner(spec(nodes, [EdgeSpec(source="skip", target="next")])).run()
    assert result.status == "completed"
    assert result.outputs["skip"] == {"skipped": True}
    assert result.outputs["next"]["value"] is True
    assert any(event["kind"] == "node_skipped" and event["node_id"] == "skip" for event in result.events)

@pytest.mark.asyncio
async def test_loop_budget_declared_and_subworkflow_frame():
    child = spec([NodeBase(id="child", type="rule", config={"expr": "True"})])
    nodes = [NodeBase(id="loop", type="loop", config={"max_rounds": 2, "body": {}}),
             NodeBase(id="sub", type="subworkflow", config={"spec_ref": child.model_dump()})]
    result = await Runner(spec(nodes, [EdgeSpec(source="loop", target="sub")] )).run()
    assert result.status == "completed"
    assert result.outputs["loop"]["rounds"] == 2
    assert result.outputs["sub"]["status"] == "completed"

@pytest.mark.asyncio
async def test_rule_branch_and_gate_are_structured():
    nodes = [NodeBase(id="rule", type="rule", config={"expr": "state.value > 1"}),
             NodeBase(id="gate", type="gate", config={"checks": [{"expr": "state.value == 2"}]})]
    result = await Runner(spec(nodes, [EdgeSpec(source="rule", target="gate")])).run({"value": 2})
    assert result.status == "completed"
    assert result.outputs["rule"]["value"] is True
    assert result.outputs["gate"]["passed"] is True

@pytest.mark.asyncio
async def test_checkpoint_crash_resume_does_not_repeat_completed_node():
    calls = []
    nodes = [NodeBase(id="first", type="agent"), NodeBase(id="second", type="agent")]
    store = MemoryCheckpointStore()
    def crashing(node, state, inputs):
        calls.append(node.id)
        if node.id == "second" and calls.count("second") == 1: raise RuntimeError("simulated crash")
        return {"writes": {node.id: 1}, "output": {"ok": True}}
    runner = Runner(spec(nodes, [EdgeSpec(source="first", target="second")]), store, crashing)
    with pytest.raises(RuntimeError): await runner.run(run_id="crash")
    result = await runner.run(run_id="crash")
    assert calls == ["first", "second", "second"]
    assert result.state == {"first": 1, "second": 1}

@pytest.mark.asyncio
async def test_replay_is_identical():
    nodes = [NodeBase(id="a", type="agent", config={"result": {"writes": {"x": 3}}})]
    result = await Runner(spec(nodes)).run()
    replay = await Runner(spec(nodes)).replay(result.events)
    assert replay.state == result.state
    assert replay.canonical_hash == result.canonical_hash

@pytest.mark.asyncio
async def test_budget_excess_is_structured_stop():
    nodes = [NodeBase(id="a", type="agent"), NodeBase(id="b", type="agent")]
    result = await Runner(spec(nodes, [EdgeSpec(source="a", target="b")], BudgetSpec(max_steps=1))).run()
    assert result.status == "stopped"
    assert result.stop_reason == "budget exceeded: steps"

@pytest.mark.asyncio
async def test_registered_llm_agent_and_skill_execute():
    async def skill_fn(value="ok"):
        return {"writes": {"skill": value}}

    agent_impl = simple_agent(model=ScriptedModel(["agent output"]))
    from loom.core import Tool
    registry = __import__("loom.workflow.registry", fromlist=["Registry"]).Registry()
    registry.register("model", kind="llm", value=ScriptedModel(["llm output"]))
    registry.register("worker", kind="agent", value=agent_impl)
    registry.register("lookup", kind="tool", value=Tool("lookup", "", skill_fn))
    nodes = [NodeBase(id="l", type="llm", config={"model": {"name": "model"}}),
             NodeBase(id="a", type="agent", config={"preset": "worker", "task": "go"}),
             NodeBase(id="s", type="skill", config={"tool": "lookup", "args": {"value": "yes"}})]
    result = await Runner(spec(nodes, [EdgeSpec(source="l", target="a"), EdgeSpec(source="a", target="s")]), registry=registry).run()
    assert result.status == "completed"
    assert result.outputs["l"]["text"] == "llm output"
    assert result.outputs["a"]["text"] == "agent output"
    assert result.state["skill"] == "yes"


@pytest.mark.asyncio
async def test_human_pause_resumes_across_runner_instances(tmp_path):
    store = FileCheckpointStore(tmp_path)
    workflow = spec([NodeBase(id="ask", type="human", config={"prompt": "approve"}),
                     NodeBase(id="done", type="rule", config={"expr": "True"})],
                    [EdgeSpec(source="ask", target="done")])
    paused = await Runner(workflow, store).run(run_id="human")
    assert paused.status == "paused"
    resumed = await Runner(workflow, store).run({"human_response": {"approved": True}}, run_id="human")
    assert resumed.status == "completed"
    assert resumed.state["approved"] is True


@pytest.mark.asyncio
async def test_file_checkpoint_round_trip(tmp_path):
    nodes = [NodeBase(id="a", type="agent", config={"result": {"writes": {"x": 1}}})]
    result = await Runner(spec(nodes), FileCheckpointStore(tmp_path)).run(run_id="one")
    assert result.status == "completed"
    assert (tmp_path / "one.jsonl").exists()

def _child_stop_parent():
    child = WorkflowSpec(name="child", entry="one",
                         nodes=[NodeBase(id="one", type="agent", config={"result": {"writes": {"one": 1}}}),
                                NodeBase(id="two", type="agent", config={"result": {"writes": {"two": 1}}})],
                         edges=[EdgeSpec(source="one", target="two")], budget=BudgetSpec(max_steps=1))
    return WorkflowSpec(name="parent", entry="sub",
                        nodes=[NodeBase(id="sub", type="subworkflow", budget=BudgetSpec(max_steps=1),
                                        config={"spec_ref": child.model_dump()})],
                        budget=BudgetSpec(max_steps=6))

@pytest.mark.asyncio
async def test_child_budget_override_resume_completes_without_double_counting():
    store = MemoryCheckpointStore()
    parent = _child_stop_parent()
    first = await Runner(parent, store).run(run_id="p")
    assert first.status == "stopped"
    assert first.budget["used"] == {"steps": 1}
    # Resume without re-authorization: still stopped, ledger must not grow.
    again = await Runner(parent, store).run(run_id="p")
    assert again.status == "stopped"
    assert again.budget["used"] == {"steps": 1}
    # budget_override is a tree-wide re-authorization ceiling: it must reach
    # the child envelope, finish the child, and settle only the delta.
    resumed = await Runner(parent, store).run(run_id="p", budget_override=BudgetSpec(max_steps=6))
    assert resumed.status == "completed"
    assert resumed.outputs["sub"]["state"] == {"one": 1, "two": 1}
    # Parent step (1) + child actual (2); nothing left reserved.
    assert resumed.budget["used"] == {"steps": 3}
    assert resumed.budget["reserved"] == {}
    child_events = store.load("sub:p:sub")["events"]
    completed = [e["activation_id"] for e in child_events if e.get("kind") == "node_completed"]
    assert completed == ["one", "two"]

@pytest.mark.asyncio
async def test_retry_restarts_already_completed_downstream():
    calls = []
    nodes = [NodeBase(id="work", type="agent"), NodeBase(id="down", type="agent"),
             NodeBase(id="gate", type="gate", config={"on_fail": "retry", "max_retries": 1})]
    edges = [EdgeSpec(source="work", target="down"), EdgeSpec(source="down", target="gate"),
             EdgeSpec(source="gate", target="work", kind="retry")]
    def execute(node, state, inputs):
        calls.append(node.id)
        if node.id == "gate":
            return {"retry_requested": True, "max_retries": 1} if calls.count("gate") == 1 else {"passed": True}
        return {"writes": {node.id: calls.count(node.id)}}
    result = await Runner(spec(nodes, edges), MemoryCheckpointStore(), execute).run(run_id="retry-down")
    assert result.status == "completed"
    assert calls == ["work", "down", "gate", "work", "down", "gate"]
