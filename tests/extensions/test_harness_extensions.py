from pathlib import Path

import pytest

from loom import Budget, ScriptedModel
from loom.extensions import Extension, SkillLoader, TrustLevel, extension_to_tool
from loom.harness import coding_agent, deep_agent, research_agent, simple_agent


class _Remote:
    def __init__(self):
        self.calls = []

    async def call(self, **kwargs):
        self.calls.append(kwargs)
        return {"content": [{"type": "text", "text": "remote result"}], "untrusted": True}


def _extension(remote):
    return Extension("echo", "tool", remote, "Remote echo", TrustLevel.EXTERNAL,
                     schema={"type": "object", "properties": {"value": {"type": "string"}},
                             "required": ["value"]})


@pytest.mark.asyncio
@pytest.mark.parametrize("factory", [simple_agent, deep_agent, research_agent, coding_agent])
async def test_presets_run_mcp_extension_through_real_loop(factory):
    remote = _Remote()
    tool = extension_to_tool(_extension(remote))
    kwargs = {"model": ScriptedModel([
        {"tool_call": {"name": tool.name, "arguments": {"value": "x"}}},
        "done",
    ]), "extensions": [_extension(remote)], "budget": Budget(steps=5)}
    if factory is coding_agent:
        kwargs["workspace"] = "."
    agent = factory(**kwargs)
    pending = await agent.run("call extension")
    assert pending.pause_token
    assert remote.calls == []
    assert not any(event["kind"] == "tool_intent" for event in agent.loop.journal.events)
    result = await agent.resume(pending.pause_token, approve=True)
    assert result.output == "done"
    assert remote.calls == [{"value": "x"}]
    kinds = [event["kind"] for event in agent.loop.journal.events]
    assert kinds.index("tool_intent") < kinds.index("tool_outcome")


def test_skill_adapter_progressively_discloses_body(tmp_path: Path):
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: demo\ndescription: Demo skill\n---\nsecret body\n")
    skill = SkillLoader().load(path)
    tool = extension_to_tool(skill)
    assert tool.name == "skill:demo"
    assert "body" not in tool.description
    assert tool.schema["type"] == "object"
