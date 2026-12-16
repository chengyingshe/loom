"""LOOM Studio thin backend: spec/layout CRUD, validation, runs, approvals.

SQLite storage, no auth (local/dev tool). Install: pip install loomai[studio]
Run: uvicorn loom.studio.server.app:app --port 8765
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from dataclasses import asdict

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from loom.studio.importer import import_source
from loom.workflow.canonical import spec_hash
from loom.workflow.checkpoint import MemoryCheckpointStore
from loom.workflow.runner import Runner
from loom.workflow.spec import WorkflowSpec
from loom.workflow.validate import validate


class SpecIn(BaseModel):
    spec: dict
    layout: dict = {}

class RunIn(BaseModel):
    inputs: dict = {}
    stepped: bool = False
    breakpoints: list[str] = []

class ApprovalIn(BaseModel):
    decision: str  # approve | reject
    response: dict = {}

class ImportIn(BaseModel):
    source: str
    name: str | None = None
    layout: dict = {}

class ReplayIn(BaseModel):
    events: list[dict] | None = None
    inputs: dict = {}

class ExportIn(BaseModel):
    spec: dict


def _export_payload(spec: WorkflowSpec) -> dict:
    source = spec.to_source()
    source += (
        "\n\nif __name__ == \"__main__\":\n"
        "    from loom.workflow.canonical import spec_hash\n"
        "    print(f\"spec_hash: {spec_hash(spec)}\")\n"
    )
    script_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    return {"hash": spec_hash(spec), "source": source, "python": source,
            "python_hash": script_hash, "script_hash": script_hash}

def create_app(db_path: str = "studio.db") -> FastAPI:
    app = FastAPI(title="LOOM Studio")
    lock = threading.Lock()
    # Shared in-memory checkpoint store for stepped/breakpoint runs.
    # Lifetime: app-instance only (local/dev tool). State is lost on
    # server restart; a persistent store would be needed for production.
    _checkpoint_store = MemoryCheckpointStore()
    # Per-run breakpoint sets, persisted across step/resume API calls.
    # Populated on initial run; consumed by /step and /resume.
    _run_breakpoints: dict[str, set[str]] = {}
    db = sqlite3.connect(db_path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS specs(id TEXT PRIMARY KEY, name TEXT, spec TEXT, layout TEXT, hash TEXT);
    CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, spec_id TEXT, status TEXT, result TEXT);
    CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, run_id TEXT, prompt TEXT, status TEXT, response TEXT);
    """); db.commit()

    def q(sql, *a):
        with lock:
            cur = db.execute(sql, a); db.commit(); return cur

    @app.get("/api/registry")
    def registry():
        return {"node_types": ["rule","skill","llm","agent","gate","human","branch","parallel","loop","subworkflow"]}

    @app.post("/api/specs")
    def create_spec(body: SpecIn):
        try: spec = WorkflowSpec.model_validate(body.spec)
        except Exception as e: raise HTTPException(422, str(e))
        sid = uuid.uuid4().hex[:12]
        q("INSERT INTO specs VALUES(?,?,?,?,?)", sid, spec.name, json.dumps(body.spec), json.dumps(body.layout), spec_hash(spec))
        return {"id": sid, "name": spec.name, "hash": spec_hash(spec)}

    @app.post("/api/import")
    def import_spec(body: ImportIn):
        try:
            spec, report = import_source(body.source, name=body.name)
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc
        sid = uuid.uuid4().hex[:12]
        digest = spec_hash(spec)
        q("INSERT INTO specs VALUES(?,?,?,?,?)", sid, spec.name,
          json.dumps(spec.model_dump(mode="json", by_alias=True)), json.dumps(body.layout), digest)
        return {"id": sid, "name": spec.name, "hash": digest,
                "spec": spec.model_dump(mode="json", by_alias=True),
                "layout": body.layout, "report": asdict(report)}

    @app.post("/api/export")
    def export_inline(body: ExportIn):
        try:
            spec = WorkflowSpec.model_validate(body.spec)
        except Exception as exc:
            raise HTTPException(422, str(exc)) from exc
        return _export_payload(spec)

    @app.get("/api/specs")
    def list_specs():
        return [dict(r) | {"spec": json.loads(r["spec"]), "layout": json.loads(r["layout"])}
                for r in db.execute("SELECT * FROM specs")]

    @app.get("/api/specs/{sid}")
    def get_spec(sid: str):
        r = db.execute("SELECT * FROM specs WHERE id=?", (sid,)).fetchone()
        if not r: raise HTTPException(404, "spec not found")
        return dict(r) | {"spec": json.loads(r["spec"]), "layout": json.loads(r["layout"])}

    @app.get("/api/specs/{sid}/export")
    def export_spec(sid: str):
        row = get_spec(sid)
        spec = WorkflowSpec.model_validate(row["spec"])
        return {"id": sid, **_export_payload(spec)}

    @app.put("/api/specs/{sid}")
    def update_spec(sid: str, body: SpecIn):
        get_spec(sid)
        try: spec = WorkflowSpec.model_validate(body.spec)
        except Exception as e: raise HTTPException(422, str(e))
        q("UPDATE specs SET name=?,spec=?,layout=?,hash=? WHERE id=?",
          spec.name, json.dumps(body.spec), json.dumps(body.layout), spec_hash(spec), sid)
        return {"id": sid, "hash": spec_hash(spec)}

    @app.delete("/api/specs/{sid}")
    def delete_spec(sid: str):
        get_spec(sid); q("DELETE FROM specs WHERE id=?", sid); return {"deleted": sid}

    @app.post("/api/validate")
    def validate_spec(body: SpecIn):
        try: spec = WorkflowSpec.model_validate(body.spec)
        except Exception as e: return {"valid": False, "issues": [{"level":"error","code":"schema","message":str(e)}]}
        r = validate(spec)
        return {"valid": r.valid, "issues": [vars(i) for i in r.issues]}

    @app.post("/api/specs/{sid}/runs")
    async def run_spec(sid: str, body: RunIn):
        row = get_spec(sid); spec = WorkflowSpec.model_validate(row["spec"])
        rid = uuid.uuid4().hex[:12]
        stop_after = 1 if body.stepped else None
        stop_nodes = set(body.breakpoints) if body.breakpoints else None
        # Persist breakpoints for this run so /step and /resume can reuse them.
        if body.breakpoints:
            _run_breakpoints[rid] = set(body.breakpoints)
        result = await Runner(spec, _checkpoint_store).run(body.inputs, run_id=rid,
                                                           stop_after=stop_after, stop_nodes=stop_nodes)
        payload = {"status": result.status, "state": result.state, "events": result.events,
                   "stop_reason": result.stop_reason, "hash": result.canonical_hash}
        q("INSERT INTO runs VALUES(?,?,?,?)", rid, sid, result.status, json.dumps(payload, default=str))
        if result.status == "paused":
            aid = uuid.uuid4().hex[:12]
            q("INSERT INTO approvals VALUES(?,?,?,?,?)", aid, rid, result.stop_reason or "", "pending", "{}")
            payload["approval_id"] = aid
        return {"id": rid, **payload}

    @app.get("/api/runs/{rid}")
    def get_run(rid: str):
        r = db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
        if not r: raise HTTPException(404, "run not found")
        return {"id": rid, "spec_id": r["spec_id"], **json.loads(r["result"])}

    @app.get("/api/runs/{rid}/journal")
    def get_journal(rid: str):
        run = get_run(rid)
        return {"run_id": rid, "events": run.get("events", []),
                "hash": run.get("hash"), "status": run.get("status")}

    @app.post("/api/runs/{rid}/replay")
    async def replay_run(rid: str, body: ReplayIn):
        row = get_run(rid)
        spec_row = get_spec(row["spec_id"])
        spec = WorkflowSpec.model_validate(spec_row["spec"])
        events = body.events if body.events is not None else row.get("events", [])
        result = await Runner(spec).replay(events, inputs=body.inputs)
        return {"id": rid, "status": result.status, "state": result.state,
                "events": result.events, "stop_reason": result.stop_reason,
                "hash": result.canonical_hash}

    @app.post("/api/runs/{rid}/step")
    async def step_run(rid: str):
        """Execute exactly one more activation from a stepped/breakpoint run."""
        row = get_run(rid)
        spec_row = get_spec(row["spec_id"])
        spec = WorkflowSpec.model_validate(spec_row["spec"])
        # Reuse persisted breakpoints so they survive across step calls.
        bp = _run_breakpoints.get(rid)
        # If the run is currently paused at a breakpoint, suppress that node's
        # breakpoint check once so step can advance past it (avoid infinite loop).
        skip_bp = None
        if row.get("status") == "breakpoint":
            reason = row.get("stop_reason", "")
            if isinstance(reason, str) and reason.startswith("breakpoint:"):
                skip_bp = reason[len("breakpoint:"):]
        terminal = {"completed", "failed", "stopped", "cancelled"}
        result = await Runner(spec, _checkpoint_store).run(run_id=rid, stop_after=1,
                                                           stop_nodes=bp,
                                                           skip_breakpoint_once=skip_bp)
        payload = {"status": result.status, "state": result.state, "events": result.events,
                   "stop_reason": result.stop_reason, "hash": result.canonical_hash}
        q("UPDATE runs SET status=?,result=? WHERE id=?",
          result.status, json.dumps(payload, default=str), rid)
        # Clean up breakpoint map on terminal states to avoid unbounded growth.
        if result.status in terminal:
            _run_breakpoints.pop(rid, None)
        return {"id": rid, **payload}

    @app.post("/api/runs/{rid}/resume")
    async def resume_run(rid: str):
        """Resume a breakpoint/stepped run to completion (no stop constraints)."""
        row = get_run(rid)
        spec_row = get_spec(row["spec_id"])
        spec = WorkflowSpec.model_validate(spec_row["spec"])
        result = await Runner(spec, _checkpoint_store).run(run_id=rid)
        payload = {"status": result.status, "state": result.state, "events": result.events,
                   "stop_reason": result.stop_reason, "hash": result.canonical_hash}
        q("UPDATE runs SET status=?,result=? WHERE id=?",
          result.status, json.dumps(payload, default=str), rid)
        # Clean up breakpoint map on terminal states.
        terminal = {"completed", "failed", "stopped", "cancelled"}
        if result.status in terminal:
            _run_breakpoints.pop(rid, None)
        return {"id": rid, **payload}

    @app.get("/api/approvals")
    def list_approvals():
        return [dict(r) for r in db.execute("SELECT * FROM approvals WHERE status='pending'")]

    @app.post("/api/approvals/{aid}")
    def decide(aid: str, body: ApprovalIn):
        r = db.execute("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()
        if not r: raise HTTPException(404, "approval not found")
        if body.decision not in ("approve", "reject"): raise HTTPException(422, "decision must be approve|reject")
        q("UPDATE approvals SET status=?,response=? WHERE id=?",
          "approved" if body.decision == "approve" else "rejected", json.dumps(body.response), aid)
        return {"id": aid, "status": body.decision}

    return app

app = create_app()
