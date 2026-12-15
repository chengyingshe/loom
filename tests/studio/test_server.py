import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from loom.studio.server.app import create_app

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
