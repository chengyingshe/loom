import pytest

from loom.workflow import AgentConfig, NodeBase, ParallelConfig, WorkflowSpec


def test_spec_round_trip():
    spec = WorkflowSpec(name="demo", entry="start", nodes=[NodeBase(id="start", type="rule")])
    assert WorkflowSpec.model_validate(spec.model_dump()).name == "demo"

def test_agent_requires_one_ref():
    with pytest.raises(ValueError):
        AgentConfig(task={"$const": "x"}, preset="simple", agent_ref="custom")

def test_parallel_quorum_requires_value():
    with pytest.raises(ValueError):
        ParallelConfig(join="quorum")
