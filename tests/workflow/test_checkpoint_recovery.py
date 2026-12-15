import json
import multiprocessing
import os
import time

import pytest

from loom.workflow import FileCheckpointStore, MemoryCheckpointStore, NodeBase, Runner, WorkflowSpec
from loom.workflow.checkpoint import CheckpointCorruptError


def make(nodes):
    return WorkflowSpec(name="recovery", entry=nodes[0].id, nodes=nodes)


def _crash_worker(root):
    async def run():
        async def executor(node, state, inputs):
            if node.id == "slow":
                await asyncio.sleep(5)
            return {"writes": {node.id: True}}
        await Runner(make([NodeBase(id="first", type="agent"), NodeBase(id="slow", type="agent")]),
                     FileCheckpointStore(root), executor).run(run_id="crash")
    import asyncio
    asyncio.run(run())


def test_subprocess_hard_kill_resumes_from_checkpoint(tmp_path):
    process = multiprocessing.Process(target=_crash_worker, args=(str(tmp_path),))
    process.start()
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if (tmp_path / "crash.jsonl").exists():
            break
        time.sleep(0.01)
    os.kill(process.pid, 9)
    process.join(3)
    assert process.exitcode != 0
    result = __import__("asyncio").run(
        Runner(make([NodeBase(id="first", type="agent"), NodeBase(id="slow", type="agent")]),
               FileCheckpointStore(tmp_path), lambda node, state, inputs: {"writes": {node.id: True}}).run(run_id="crash")
    )
    assert result.status == "completed"
    assert result.state == {"first": True, "slow": True}


def test_file_checkpoint_reports_corrupt_snapshot(tmp_path):
    path = tmp_path / "run.jsonl"
    path.write_text(json.dumps({"state": {"ok": True}}) + "\n{\"state\":", encoding="utf-8")

    with pytest.raises(CheckpointCorruptError):
        FileCheckpointStore(tmp_path).load("run")


@pytest.mark.asyncio
async def test_runner_returns_structured_failure_for_corrupt_checkpoint(tmp_path):
    path = tmp_path / "run.jsonl"
    path.write_text("not-json\n", encoding="utf-8")
    calls = []

    def executor(node, state, inputs):
        calls.append(node.id)
        return {"writes": {"ran": True}}

    result = await Runner(make([NodeBase(id="write", type="skill")]), FileCheckpointStore(tmp_path), executor).run(run_id="run")

    assert result.status == "failed"
    assert "corrupt checkpoint" in result.stop_reason
    assert calls == []


@pytest.mark.asyncio
async def test_pending_write_is_applied_once_after_crash(tmp_path):
    store = FileCheckpointStore(tmp_path)
    calls = 0

    def writer(node, state, inputs):
        nonlocal calls
        calls += 1
        return {"writes": {"items": ["once"]}, "output": {"ok": True}}

    original_save = store.save

    def crash_after_intent(run_id, snapshot):
        if snapshot.get("events", []) and snapshot["events"][-1]["kind"] == "pending_writes":
            original_save(run_id, snapshot)
            raise RuntimeError("crash")
        return original_save(run_id, snapshot)

    store.save = crash_after_intent
    with pytest.raises(RuntimeError):
        await Runner(make([NodeBase(id="write", type="skill")]), store, writer).run(run_id="run")

    store.save = original_save
    result = await Runner(make([NodeBase(id="write", type="skill")]), store, writer).run(run_id="run")

    assert result.status == "completed"
    assert result.state["items"] == ["once"]
    assert calls == 1


@pytest.mark.asyncio
async def test_spec_hash_mismatch_does_not_execute_nodes(tmp_path):
    store = MemoryCheckpointStore()
    workflow = make([NodeBase(id="write", type="skill")])
    await Runner(workflow, store, lambda node, state, inputs: {"writes": {"ran": True}}).run(run_id="run")
    store._items["run"][-1]["canonical_hash"] = "different"
    calls = []

    result = await Runner(workflow, store, lambda node, state, inputs: calls.append(node.id)).run(run_id="run")

    assert result.status == "failed"
    assert "spec changed" in result.stop_reason
    assert calls == []
