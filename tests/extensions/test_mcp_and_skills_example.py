import asyncio
import subprocess
import sys
from pathlib import Path

import pytest

from loom.extensions import ExtensionRegistry, MCPClient, SkillLoader
from loom.sandbox import LocalSandbox

ROOT = Path(__file__).parents[2]


@pytest.mark.asyncio
async def test_fixture_protocol_discovery_call_and_description_reapproval():
    client = await MCPClient([sys.executable, str(ROOT / "examples/mcp_fixture_server.py")],
                             registry=ExtensionRegistry()).connect()
    try:
        tools = await client.discover()
        assert [tool.name for tool in tools] == ["add"]
        tool = tools[0]
        result = await client.call("add", {"a": 1, "b": 4}, pinned_hash=tool.description_hash)
        assert '"sum": 5' in result["content"][0]["text"]
        changed = await client.call("add", {"a": 1, "b": 4}, pinned_hash=tool.description_hash)
        assert changed["error"]["code"] == "description_hash_changed"
        assert changed["error"]["requires_approval"] is True
        assert client.registry.get("add").requires_approval
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_skill_loader_runs_script_in_allowed_sandbox(tmp_path: Path):
    (tmp_path / "run.py").write_text("print('ok')\n")
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: demo\ndescription: test\nscript: python\n---\nbody\n")
    loader = SkillLoader(LocalSandbox([tmp_path]))
    skill = loader.load(path)
    skill = skill.__class__(skill.name, skill.description, skill.body, skill.source,
                            skill.content_hash, sys.executable)
    result = await loader.run_script(skill, [str(tmp_path / "run.py")])
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"


def test_example_exits_zero():
    completed = subprocess.run([sys.executable, str(ROOT / "examples/05_mcp_and_skills.py")],
                               capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    assert "changed_requires_approval: True" in completed.stdout
