"""Zero-key MCP and Skills example: real JSON-RPC plus sandbox execution."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from loom.extensions import ExtensionRegistry, MCPClient, SkillLoader
from loom.sandbox import LocalSandbox

try:
    from examples.model_config import print_no_model_mode
except ModuleNotFoundError:
    from model_config import print_no_model_mode


async def main() -> None:
    """MCP and Skills are extension demos and intentionally do not use an LLM."""
    print_no_model_mode()
    root = Path(__file__).parent
    command = [sys.executable, str(root / "mcp_fixture_server.py")]
    client = await MCPClient(command, registry=ExtensionRegistry()).connect()
    try:
        tools = await client.discover()
        tool = tools[0]
        first = await client.call(tool.name, {"a": 2, "b": 3}, pinned_hash=tool.description_hash)
        # The fixture changes its advertised description after the first call.
        # A changed external description is not silently accepted: it requests approval.
        changed = await client.call(tool.name, {"a": 2, "b": 3}, pinned_hash=tool.description_hash)
        with tempfile.TemporaryDirectory() as directory:
            skill_dir = Path(directory)
            (skill_dir / "run.py").write_text("print('skill sandbox ok')\n")
            skill_file = skill_dir / "SKILL.md"
            skill_file.write_text(
                "---\nname: demo\ndescription: Zero-key demo skill\nscript: python\n---\n"
                "A skill loaded from SKILL.md.\n"
            )
            skill = SkillLoader(LocalSandbox([skill_dir])).load(skill_file)
            skill = skill.__class__(skill.name, skill.description, skill.body, skill.source,
                                    skill.content_hash, sys.executable)
            result = await SkillLoader(LocalSandbox([skill_dir])).run_script(skill, [str(skill_dir / "run.py")])
        print("discovered:", [item.name for item in tools])
        print("mcp_result:", first["content"][0]["text"])
        print("mcp_untrusted:", first["untrusted"])
        print("changed_requires_approval:", changed["error"]["requires_approval"])
        print("skill:", result.stdout.strip())
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
