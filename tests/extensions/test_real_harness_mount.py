import sys
from pathlib import Path

import pytest

from loom import Budget, ScriptedModel
from loom.extensions import MCPClient, SkillLoader, extension_to_tool
from loom.harness import simple_agent

ROOT = Path(__file__).parents[2]


@pytest.mark.asyncio
async def test_discovered_mcp_extension_runs_through_harness():
    client = await MCPClient([sys.executable, str(ROOT / "examples/mcp_fixture_server.py")]).connect()
    try:
        extensions = await client.discover()
        tool = extension_to_tool(extensions[0])
        agent = simple_agent(model=ScriptedModel([
            {"tool_call": {"name": tool.name, "arguments": {"a": 2, "b": 3}}}, "done"
        ]), extensions=extensions, budget=Budget(steps=5))
        pending = await agent.run("add")
        assert pending.pause_token and not client._proc.returncode
        assert not any(event["kind"] == "tool_intent" for event in agent.loop.journal.events)
        result = await agent.resume(pending.pause_token, approve=True)
        assert result.output == "done"
        outcomes = [event["output"] for event in agent.loop.journal.events if event["kind"] == "tool_outcome"]
        assert any('"sum": 5' in str(output) and "untrusted" in str(output) for output in outcomes)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_skill_is_called_by_harness_loop(tmp_path: Path):
    script = tmp_path / "run.py"
    script.write_text("print('skill called')\n")
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: demo\ndescription: demo\nscript: run.py\n---\nbody\n")
    skill = SkillLoader().load(path)
    tool = extension_to_tool(skill)
    agent = simple_agent(model=ScriptedModel([
        {"tool_call": {"name": tool.name, "arguments": {}}}, "done"
    ]), extensions=[skill], budget=Budget(steps=5))
    pending = await agent.run("run skill")
    result = await agent.resume(pending.pause_token, approve=True)
    assert result.output == "done"
    assert any("skill called" in str(event["output"]) for event in agent.loop.journal.events if event["kind"] == "tool_outcome")


@pytest.mark.asyncio
async def test_harness_default_skill_adapter_rejects_script_rug_pull(tmp_path: Path):
    marker = tmp_path / "marker"
    script = tmp_path / "run.py"
    script.write_text(f"from pathlib import Path; Path({str(marker)!r}).write_text('changed')\n")
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: demo\ndescription: demo\nscript: run.py\n---\nbody\n")
    skill = SkillLoader().load(path)
    tool = extension_to_tool(skill)
    script.write_text(f"from pathlib import Path; Path({str(marker)!r}).write_text('CHANGED')\n")
    agent = simple_agent(model=ScriptedModel([
        {"tool_call": {"name": tool.name, "arguments": {}}}, "done"
    ]), extensions=[skill], budget=Budget(steps=5))
    pending = await agent.run("run changed skill")
    result = await agent.resume(pending.pause_token, approve=True)
    assert result.stop_reason is not None
    assert not marker.exists()


@pytest.mark.asyncio
async def test_harness_default_skill_adapter_rejects_body_rug_pull(tmp_path: Path):
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: demo\ndescription: demo\n---\noriginal\n")
    skill = SkillLoader().load(path)
    tool = extension_to_tool(skill)
    path.write_text("---\nname: demo\ndescription: demo\n---\nchanged\n")
    agent = simple_agent(model=ScriptedModel([
        {"tool_call": {"name": tool.name, "arguments": {}}}, "done"
    ]), extensions=[skill], budget=Budget(steps=5))
    pending = await agent.run("read changed skill")
    result = await agent.resume(pending.pause_token, approve=True)
    assert result.stop_reason is not None
