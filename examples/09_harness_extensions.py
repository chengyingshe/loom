"""Zero-key harness + MCP/Skills adapter demonstration."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

try:
    from examples.model_config import make_model
except ModuleNotFoundError:
    from model_config import make_model
from loom import Budget
from loom.extensions import MCPClient, SkillLoader, extension_to_tool
from loom.harness import simple_agent

try:
    from examples.model_config import print_model_mode
except ModuleNotFoundError:
    from model_config import print_model_mode


async def main() -> None:
    root = Path(__file__).parent
    client = await MCPClient([sys.executable, str(root / "mcp_fixture_server.py")]).connect()
    try:
        extensions = await client.discover()
        mcp_tool = extension_to_tool(extensions[0])
        with tempfile.TemporaryDirectory() as directory:
            skill_path = Path(directory) / "SKILL.md"
            skill_path.write_text("---\nname: demo\ndescription: local demo\n---\nbody is disclosed on call\n")
            skill = SkillLoader().load(skill_path)
            skill_tool = extension_to_tool(skill)
            model = make_model([
                {"tool_call": {"name": mcp_tool.name, "arguments": {"a": 2, "b": 3}}},
                {"tool_call": {"name": skill_tool.name, "arguments": {}}}, "finished"
            ])
            print_model_mode(model)
            agent = simple_agent(model=model, tools=[], extensions=[*extensions, skill], budget=Budget(steps=8))
            pending = await agent.run("use the fixture and skill")
            print("approval_required:", bool(pending.pause_token))
            pending = await agent.resume(pending.pause_token, approve=True)
            print("skill_approval_required:", bool(pending.pause_token))
            result = await agent.resume(pending.pause_token, approve=True)
            print("output:", result.output)
            print("journal:", [event["kind"] for event in agent.loop.journal.events])
            outcomes = [event["output"] for event in agent.loop.journal.events if event["kind"] == "tool_outcome"]
            print("mcp_sum:", any('"sum": 5' in str(item) for item in outcomes))
            print("skill_body:", any("body is disclosed" in str(item) for item in outcomes))
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
