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
