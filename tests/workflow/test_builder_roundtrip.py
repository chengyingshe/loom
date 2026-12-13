import random

from loom.workflow import (

    WorkflowSpec,
    agent,
    branch,
    gate,
    human,
    llm,
    loop,
    parallel,
    rule,
    skill,
    spec_hash,
    subworkflow,
    Workflow,
)


def test_builder_declares_all_ten_node_types():
    declarations = [
        ("rule", rule(fn="check")),
        ("skill", skill(tool="lookup")),
        ("llm", llm(model="scripted", prompt="hello")),
        ("agent", agent("agent", preset="worker", task="do it")),
        ("gate", gate(checks=[])),
        ("human", human(prompt="approve", form={})),
        ("branch", branch(when="state.ok")),
        ("parallel", parallel("fanout", join="all")),
        ("loop", loop(body={}, max_rounds=2)),
        ("subworkflow", subworkflow(spec_ref={"name": "child"})),
    ]
    workflow = Workflow("all_nodes")
    for index, (kind, declaration) in enumerate(declarations):
        workflow.node(f"{kind}_{index}", declaration)
    assert {node.type for node in workflow.spec.nodes} == {kind for kind, _ in declarations}


def test_ir_builder_roundtrip_preserves_canonical_hash_for_random_specs():
    rng = random.Random(9)
    for case in range(20):
        nodes = [
            # Vary configs while retaining a valid, connected graph.
            __import__("loom.workflow", fromlist=["NodeBase"]).NodeBase(
                id="start", type="rule", config={"fn": f"check_{rng.randrange(4)}"}
            ),
            __import__("loom.workflow", fromlist=["NodeBase"]).NodeBase(
                id="finish", type="llm", config={"model": {"name": "scripted"}, "prompt": str(case)}
            ),
        ]
        original = WorkflowSpec(name=f"roundtrip_{case}", nodes=nodes, edges=[{"source": "start", "target": "finish"}], entry="start")
        restored = Workflow.from_spec(original).spec
        assert spec_hash(restored) == spec_hash(original)
