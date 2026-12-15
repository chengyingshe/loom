"""Executable acceptance evidence for the Studio/Example 3 contract."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from loom.studio import import_source
from loom.workflow import EdgeSpec, FileCheckpointStore, NodeBase, Runner, WorkflowSpec

ROOT = Path(__file__).resolve().parents[2]


def test_real_example3_import_recovers_fixture_graph_counts():
    """The real Builder example must import to its documented 9-node/10-edge graph."""
    source = (ROOT / "examples" / "03_research_workflow.py").read_text(encoding="utf-8")
    imported, report = import_source(source, name="research_report")

    assert len(imported.nodes) == 9
    assert len(imported.edges) == 10
    assert report.opaque == []


def test_studio_roundtrip_script_executes_and_reports_stable_hash():
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    completed = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "06_studio_roundtrip.py")],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    assert "spec_hash: " in completed.stdout
    assert "roundtrip_hash_matches: True" in completed.stdout


@pytest.mark.asyncio
async def test_journal_replay_and_pause_resume_are_observable(tmp_path):
    workflow = WorkflowSpec(
        name="studio_evidence",
        entry="ask",
        nodes=[
            NodeBase(id="ask", type="human", config={"prompt": "approve"}),
            NodeBase(id="write", type="rule", config={"expr": "True"}),
        ],
        edges=[EdgeSpec(source="ask", target="write")],
    )
    store = FileCheckpointStore(tmp_path)

    paused = await Runner(workflow, store).run(run_id="evidence")
    assert paused.status == "paused"
    assert paused.events[-1]["kind"] == "human_pending"

    resumed = await Runner(workflow, store).run(
        {"human_response": {"approved": True}}, run_id="evidence"
    )
    assert resumed.status == "completed"
    replay = await Runner(workflow).replay(resumed.events)
    assert replay.state["approved"] is True
    assert replay.state.keys() >= {"approved"}
    assert replay.canonical_hash == resumed.canonical_hash
