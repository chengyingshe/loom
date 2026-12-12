from loom.studio import import_source
from loom.workflow import spec_hash


def test_builder_import_is_static_and_recovers_nodes_and_edges():
    source = '''
from loom.workflow import Workflow
wf = Workflow("demo")
wf.state(answer=str).node("start", {"type": "rule", "fn": "app.start"}).node("finish", {"type": "rule"}).edge("start", "finish")
raise RuntimeError("must not execute")
'''
    spec, report = import_source(source)
    assert spec.name == "demo"
    assert [node.id for node in spec.nodes] == ["start", "finish"]
    assert [(edge.source, edge.target) for edge in spec.edges] == [("start", "finish")]
    assert spec.metadata.origin == "import"
    assert any("Builder API" in finding.message for finding in report.findings)


def test_common_patterns_and_unbounded_loop_are_reported():
    source = '''
from loom import tool, deep_agent
@tool
def lookup(query: str):
    return query

def run(model, items):
    agent = deep_agent("research")
    for item in items:
        model.complete(item)
    if items:
        return lookup(items[0])
'''
    spec, report = import_source(source)
    kinds = {node.type for node in spec.nodes}
    assert "skill" in kinds
    assert "agent" in kinds
    assert "loop" in kinds
    assert "llm" in kinds
    assert report.confirmations
    assert report.warnings


def test_unknown_code_degrades_to_opaque_rule_without_execution():
    spec, report = import_source('''
import os
os.system("touch SHOULD_NOT_EXIST")
''')
    assert len(spec.nodes) == 1
    assert spec.nodes[0].type == "rule"
    assert spec.nodes[0].config["opaque"] is True
    assert report.opaque


def test_export_import_round_trip_preserves_spec_hash():
    source = '''
from loom.workflow import Workflow
wf = Workflow("roundtrip").state(answer=str).node("start", {"type": "rule", "fn": "app.start"}).node("finish", {"type": "rule"}).edge("start", "finish")
'''
    original, _ = import_source(source)
    exported = original.to_source()
    restored, report = import_source(exported)
    assert spec_hash(restored) == spec_hash(original)
    assert "serialized WorkflowSpec" in report.recognized


def test_syntax_error_is_rejected():
    try:
        import_source("def broken(:")
    except ValueError as exc:
        assert "cannot import" in str(exc)
    else:
        raise AssertionError("invalid source should fail")
