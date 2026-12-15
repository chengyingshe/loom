import pytest

from loom import Budget, ScriptedModel, coding_agent
from loom.core.loop import DeferredToolRequests
from loom.sandbox import LocalSandbox, SandboxLimits
from loom.harness import simple_agent, research_agent


@pytest.mark.asyncio
async def test_coding_tools_do_not_execute_before_approval(tmp_path):
    marker = tmp_path / "marker"
    sandbox = LocalSandbox([tmp_path])
    agent = coding_agent(
        model=ScriptedModel([{"tool_call": {"name": "write_file", "arguments": {
            "path": str(marker), "content": "approved"}}}]),
        sandbox=sandbox, budget=Budget(steps=3),
    )

    pending = await agent.run("write the marker")

    assert isinstance(pending, DeferredToolRequests)
    assert not marker.exists()

    result = await pending.resume(pending.pause_token, approve=True)
    assert result.stop_reason is not None
    assert marker.read_text() == "approved"


@pytest.mark.asyncio
async def test_coding_command_executes_only_after_approval(tmp_path):
    sandbox = LocalSandbox([tmp_path])
    output = tmp_path / "command-output"
    agent = coding_agent(
        model=ScriptedModel([{"tool_call": {"name": "run_command", "arguments": {
            "command": ["sh", "-c", f"printf executed > {output}"], "cwd": str(tmp_path)}}}]),
        sandbox=sandbox, budget=Budget(steps=3),
    )

    pending = await agent.run("run the command")
    assert isinstance(pending, DeferredToolRequests)
    assert not output.exists()

    await pending.resume(pending.pause_token, approve=True)
    assert output.read_text() == "executed"


@pytest.mark.asyncio
async def test_coding_command_rejects_path_outside_allowlist(tmp_path):
    sandbox = LocalSandbox([tmp_path])
    agent = coding_agent(
        model=ScriptedModel([{"tool_call": {"name": "run_command", "arguments": {
            "command": ["pwd"], "cwd": str(tmp_path.parent)}}}, "done"]),
        sandbox=sandbox, budget=Budget(steps=3),
    )

    pending = await agent.run("run outside")
    result = await pending.resume(pending.pause_token, approve=True)

    assert result.output == "done"
    assert "sandbox-allowed" in agent.loop.messages[-1]["content"]


@pytest.mark.asyncio
async def test_coding_command_returns_structured_timeout(tmp_path):
    sandbox = LocalSandbox([tmp_path], SandboxLimits(timeout=0.01))
    agent = coding_agent(
        model=ScriptedModel([{"tool_call": {"name": "run_command", "arguments": {
            "command": ["sh", "-c", "sleep 1"], "cwd": str(tmp_path)}}}, "done"]),
        sandbox=sandbox, budget=Budget(steps=3),
    )

    pending = await agent.run("sleep")
    result = await pending.resume(pending.pause_token, approve=True)

    assert result.output == "done"
    assert "'timed_out': True" in agent.loop.messages[-1]["content"]


def test_presets_have_intentional_middleware_profiles(tmp_path):
    simple = simple_agent(model=ScriptedModel(["ok"]))
    deep = __import__("loom").deep_agent(model=ScriptedModel(["ok"]))
    coding = coding_agent(model=ScriptedModel(["ok"]), sandbox=LocalSandbox([tmp_path]))
    assert [item.name for item in simple.loop.middleware.items] == []
    assert {item.name for item in deep.loop.middleware.items} >= {"planning", "filesystem", "summarization", "subagents"}
    assert {item.name for item in coding.loop.middleware.items} == {"planning"}


def test_research_sources_are_readable_tools():
    agent = research_agent(model=ScriptedModel(["ok"]), sources=["docs/a", "https://example.test"])
    names = {tool.name for tool in agent.loop.registry._tools.values()}
    assert "list_sources" in names and "read_source" in names
