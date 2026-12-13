import pytest
from loom.workflow import (WorkflowSpec, NodeBase, EdgeSpec, StateField, FieldSpec, BudgetSpec,
                           Runner, ArtifactRef, resolve_ref)


def mk(nodes, edges=(), state=None, **kw):
    return WorkflowSpec(name="contract", entry=kw.pop("entry", nodes[0].id), nodes=nodes,
                        edges=list(edges), state=state or {}, **kw)

@pytest.mark.parametrize("factory,code", [
    (lambda: mk([NodeBase(id="a", type="rule")], entry="missing"), "entry_missing"),
    (lambda: mk([NodeBase(id="a", type="rule")], [EdgeSpec(source="x", target="a")]), "edge_source"),
    (lambda: mk([NodeBase(id="a", type="rule")], [EdgeSpec(source="a", target="x")]), "edge_target"),
    (lambda: mk([NodeBase(id="a", type="rule"), NodeBase(id="b", type="rule")]), "unreachable"),
    (lambda: mk([NodeBase(id="a", type="rule")], state={"x": StateField(type="")}), "state_schema"),
    (lambda: mk([NodeBase(id="a", type="rule", inputs={"x": {"$state": "missing"}})]), "ref_state"),
    (lambda: mk([NodeBase(id="a", type="rule", inputs={"x": {"$node": "missing"}})]), "ref_node"),
    (lambda: mk([NodeBase(id="a", type="rule", inputs={"x": {"$artifact": ""}})]), "artifact_ref"),
    (lambda: mk([NodeBase(id="a", type="loop", config={"max_rounds": 0})]), "finite_loop"),
    (lambda: mk([NodeBase(id="a", type="gate", config={"max_retries": -1})]), "finite_gate"),
    (lambda: mk([NodeBase(id="a", type="human", config={})]), "human_wait"),
    (lambda: mk([NodeBase(id="a", type="mystery")]), "node_type"),
    (lambda: mk([NodeBase(id="a", type="rule", timeout_s=0)]), "timeout"),
    (lambda: mk([NodeBase(id="a", type="rule", budget=BudgetSpec(max_steps=0))]), "budget_bound"),
    (lambda: mk([NodeBase(id="a", type="rule")], budget=BudgetSpec(max_steps=0)), "budget_bound"),
    (lambda: mk([NodeBase(id="a", type="rule")], entry=""), "entry_missing"),
    (lambda: mk([NodeBase(id="a", type="rule")], state={"x": StateField(type="int")}, outputs={"missing": FieldSpec(type="int")}), "output_state"),
])
def test_static_contracts_are_machine_readable(factory, code):
    result = factory().validate()
    assert any(issue.code == code for issue in result.issues)


def test_reducers_and_write_declaration_are_enforced():
    state = {"items": StateField(type="list", reducer="append"), "total": StateField(type="int", reducer="sum")}
    spec = mk([NodeBase(id="a", type="agent", writes=["items", "total"])], state=state)
    from loom.workflow.state import build_state
    store = build_state(spec)
    store.apply({"items": 1, "total": 2}, allowed={"items", "total"})
    store.apply({"items": [2], "total": 3}, allowed={"items", "total"})
    assert store.snapshot() == {"items": [1, 2], "total": 5}
    with pytest.raises(ValueError, match="undeclared"):
        store.apply({"other": 1}, allowed={"items"})


def test_artifact_reference_is_opaque_and_path_refs_resolve():
    artifact = {"$artifact": "art_1", "media_type": "text/plain", "sha256": "abc"}
    assert resolve_ref(artifact, state={}, inputs={}) == artifact
    assert resolve_ref({"$node": "n", "path": "value.x"}, state={}, outputs={"n": {"value": {"x": 4}}}) == 4

@pytest.mark.asyncio
async def test_subworkflow_frame_does_not_write_parent_undeclared_key():
    child = mk([NodeBase(id="child", type="custom", config={"result": {"writes": {"private": 9}}})],
               state={"private": StateField(type="int", schema=None)})
    parent = mk([NodeBase(id="sub", type="subworkflow", config={"spec_ref": child.model_dump()})],
                state={"parent": StateField(type="int")})
    result = await Runner(parent).run()
    assert result.status == "completed"
    assert "private" not in result.state
    assert result.outputs["sub"]["state"]["private"] == 9
