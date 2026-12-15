"""Zero-key harness + MCP/Skills adapter demonstration."""
from __future__ import annotations

import asyncio
from pathlib import Path

from loom import Budget, ScriptedModel
from loom.extensions import Extension, SkillLoader, TrustLevel, extension_to_tool
from loom.harness import simple_agent


class Fixture:
    async def call(self, **kwargs):
        return {"content": [{"type": "text", "text": f"fixture:{kwargs['value']}"}], "untrusted": True}


async def main() -> None:
    skill_path = Path(__file__).parent / "_demo_skill.md"
    skill_path.write_text("---\nname: demo\ndescription: local demo\n---\nbody is disclosed on call\n")
    skill = SkillLoader().load(skill_path)
    remote = Extension("fixture", "tool", Fixture(), "local fixture", TrustLevel.EXTERNAL,
                       schema={"type": "object", "properties": {"value": {"type": "string"}},
                               "required": ["value"]})
    mcp_tool = extension_to_tool(remote)
    agent = simple_agent(model=ScriptedModel([
        {"tool_call": {"name": mcp_tool.name, "arguments": {"value": "ok"}}}, "finished"
    ]), extensions=[remote, skill], budget=Budget(steps=5))
    pending = await agent.run("use the fixture")
    print("approval_required:", bool(pending.pause_token))
    result = await agent.resume(pending.pause_token, approve=True)
    print("output:", result.output)
    print("journal:", [event["kind"] for event in agent.loop.journal.events])
    skill_path.unlink()


if __name__ == "__main__":
    asyncio.run(main())
