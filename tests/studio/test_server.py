import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from loom.studio.importer import import_source
from loom.studio.server.app import create_app
from loom.workflow import spec_hash

ROOT = Path(__file__).resolve().parents[2]
PALETTE_TYPES = {"rule", "llm", "agent", "gate", "human", "branch", "parallel", "loop"}

SPEC = {"name": "demo", "entry": "a",
        "nodes": [{"id": "a", "type": "rule", "config": {}}], "edges": []}

def client(tmp_path):
    return TestClient(create_app(str(tmp_path / "s.db")))

def test_crud_validate_run(tmp_path):
    c = client(tmp_path)
    assert c.get("/api/registry").json()["node_types"]
    r = c.post("/api/specs", json={"spec": SPEC, "layout": {"a": {"x": 1}}}); assert r.status_code == 200
    sid = r.json()["id"]; assert r.json()["hash"]
    assert c.get(f"/api/specs/{sid}").json()["layout"]["a"]["x"] == 1
    assert c.post("/api/validate", json={"spec": SPEC}).json()["valid"] in (True, False)
    run = c.post(f"/api/specs/{sid}/runs", json={"inputs": {}}).json()
    assert run["status"] in ("completed", "failed", "paused")
    assert c.get(f"/api/runs/{run['id']}").json()["id"] == run["id"]
    assert c.delete(f"/api/specs/{sid}").status_code == 200
    assert c.get(f"/api/specs/{sid}").status_code == 404

def test_invalid_spec_rejected(tmp_path):
    c = client(tmp_path)
    assert c.post("/api/specs", json={"spec": {"name": "BAD NAME!"}}).status_code == 422

def test_import_source_creates_spec_and_returns_report(tmp_path):
    c = client(tmp_path)
    source = 'from loom.workflow import Workflow\nwf = Workflow("imported").node("a", {"type": "rule"})'
    response = c.post("/api/import", json={"source": source})
    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] and payload["name"] == "imported"
    assert payload["hash"]
    assert payload["report"]["recognized"]
    assert c.get(f"/api/specs/{payload['id']}").json()["spec"]["name"] == "imported"

def test_export_includes_python_and_hash(tmp_path):
    c = client(tmp_path)
    sid = c.post("/api/specs", json={"spec": SPEC}).json()["id"]
    response = c.get(f"/api/specs/{sid}/export")
    assert response.status_code == 200
    payload = response.json()
    assert payload["hash"] == c.get(f"/api/specs/{sid}").json()["hash"]
    assert "WorkflowSpec.model_validate" in payload["python"]

def test_run_journal_and_replay(tmp_path):
    c = client(tmp_path)
    sid = c.post("/api/specs", json={"spec": SPEC}).json()["id"]
    run = c.post(f"/api/specs/{sid}/runs", json={"inputs": {}}).json()
    journal = c.get(f"/api/runs/{run['id']}/journal")
    assert journal.status_code == 200
    assert journal.json()["events"] == run["events"]
    replay = c.post(f"/api/runs/{run['id']}/replay", json={})
    assert replay.status_code == 200
    assert replay.json()["status"] == "completed"


def test_registry_supports_requested_palette_types(tmp_path):
    c = client(tmp_path)
    assert PALETTE_TYPES <= set(c.get("/api/registry").json()["node_types"])


def test_repeated_save_is_hash_stable_and_config_edit_changes_hash(tmp_path):
    c = client(tmp_path)
    first = c.post("/api/specs", json={"spec": SPEC, "layout": {"a": {"x": 1}}}).json()
    sid = first["id"]
    second = c.put(f"/api/specs/{sid}", json={"spec": SPEC, "layout": {"a": {"x": 9}}}).json()
    assert second["hash"] == first["hash"]
    changed = {**SPEC, "nodes": [{"id": "a", "type": "rule", "config": {"expr": "True"}}]}
    third = c.put(f"/api/specs/{sid}", json={"spec": changed}).json()
    assert third["hash"] != first["hash"]


def test_inline_export_executes_and_matches_saved_hash(tmp_path):
    c = client(tmp_path)
    spec = {"name": "export_demo", "entry": "start",
            "nodes": [{"id": "start", "type": "rule", "config": {"expr": "True"}}], "edges": []}
    saved = c.post("/api/specs", json={"spec": spec}).json()
    exported = c.post("/api/export", json={"spec": spec})
    assert exported.status_code == 200
    payload = exported.json()
    assert payload["hash"] == saved["hash"]
    script = tmp_path / "exported_workflow.py"
    script.write_text(payload["source"], encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(script)], cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert f"spec_hash: {saved['hash']}" in completed.stdout
    restored, _ = import_source(script.read_text(encoding="utf-8"))
    assert spec_hash(restored) == saved["hash"]


def test_real_example_import_api_reports_graph_counts(tmp_path):
    c = client(tmp_path)
    source = (ROOT / "examples" / "03_research_workflow.py").read_text(encoding="utf-8")
    response = c.post("/api/import", json={"source": source, "name": "research_report"})
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["spec"]["nodes"]) == 9
    assert len(payload["spec"]["edges"]) == 10
    assert payload["report"]["opaque"] == []


def test_human_and_gate_pause_events_are_visible(tmp_path):
    c = client(tmp_path)
    human_spec = {"name": "human_demo", "entry": "ask",
                  "nodes": [{"id": "ask", "type": "human", "config": {"prompt": "approve"}},
                            {"id": "write", "type": "rule", "config": {"expr": "True"}}],
                  "edges": [{"source": "ask", "target": "write"}]}
    sid = c.post("/api/specs", json={"spec": human_spec}).json()["id"]
    run = c.post(f"/api/specs/{sid}/runs", json={"inputs": {}}).json()
    assert run["status"] == "paused"
    assert any(e["kind"] == "human_pending" for e in run["events"])
    assert c.get("/api/approvals").json()
    journal = c.get(f"/api/runs/{run['id']}/journal").json()
    assert journal["events"] == run["events"]

    gate_spec = {"name": "gate_demo", "entry": "check",
                 "nodes": [{"id": "check", "type": "gate",
                            "config": {"checks": [{"expr": "False"}], "on_fail": "retry",
                                       "max_retries": 1,
                                       "fallback": {"error": {"code": "gate_failed"}, "terminal": True}}}],
                 "edges": []}
    gid = c.post("/api/specs", json={"spec": gate_spec}).json()["id"]
    gate_run = c.post(f"/api/specs/{gid}/runs", json={"inputs": {}}).json()
    assert gate_run["status"] == "failed"
    assert any(e["kind"] == "node_retry" for e in gate_run["events"])
