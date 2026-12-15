from __future__ import annotations

import pytest

from loom import Budget, ScriptedModel, deep_agent
from loom.core.loop import DeferredToolRequests
from loom.middleware import DiskFileSystem, PathTraversalError, VirtualFileSystem


def call(name: str, arguments: dict) -> dict:
    return {"tool_call": {"name": name, "arguments": arguments}}


def test_disk_filesystem_rejects_escape_absolute_and_symlink(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.write_text("secret")
    (root / "link").symlink_to(outside)
    fs = DiskFileSystem(root)

    fs.write("ok.txt", "value")
    assert fs.read("ok.txt")["content"] == "value"
    for path in ("../outside", "a/../../outside", str(outside), "link"):
        with pytest.raises(PathTraversalError):
            fs.read(path)


@pytest.mark.asyncio
async def test_memory_is_injected_and_writes_are_approval_gated_and_persistent(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "AGENTS.md").write_text("workspace rules")
    (root / ".loom").mkdir()
    (root / ".loom" / "memory.md").write_text("remember this")
    model = ScriptedModel([
        call("write_memory", {"content": "new memory"}),
        {"text": "done"},
    ])
    agent = deep_agent(model=model, workspace=root, budget=Budget(steps=5))

    pending = await agent.run("save memory")
    assert isinstance(pending, DeferredToolRequests)
    first = [dict(item) for item in model.calls[0].messages]
    assert not (root / ".loom" / "memory.md").read_text() == "new memory"
    result = await pending.resume(pending.pause_token, approve=True)
    assert result.output == "done"
    assert (root / ".loom" / "memory.md").read_text() == "new memory"
    assert any("workspace rules" in item["content"] for item in first if item["role"] == "system")
    assert any("remember this" in item["content"] for item in first if item["role"] == "system")

    second_model = ScriptedModel([{"text": "read back"}])
    second = deep_agent(model=second_model, workspace=root, budget=Budget(steps=2))
    await second.run("inspect")
    assert any("new memory" in item["content"] for item in second_model.calls[0].messages)


@pytest.mark.asyncio
async def test_memory_write_rejection_does_not_change_disk(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / ".loom").mkdir()
    (root / ".loom" / "memory.md").write_text("old")
    agent = deep_agent(
        model=ScriptedModel([call("write_memory", {"content": "new"})]),
        workspace=root, budget=Budget(steps=3),
    )

    pending = await agent.run("overwrite")
    assert isinstance(pending, DeferredToolRequests)
    await pending.resume(pending.pause_token, approve=False, reason="no")
    assert (root / ".loom" / "memory.md").read_text() == "old"


def test_virtual_filesystem_remains_compatible():
    fs = VirtualFileSystem()
    fs.write("memory.md", "ok")
    assert fs.exists("memory.md")
    assert fs.read("memory.md") == "ok"
