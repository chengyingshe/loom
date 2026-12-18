"""Adapters from extensions to the core Tool contract."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from loom.core.tools import Tool

from .registry import Extension
from .skills import Skill, SkillLoader


def extension_to_tool(extension: Extension | Skill, *, loader: SkillLoader | None = None) -> Tool:
    if isinstance(extension, Skill):
        async def invoke(**kwargs: Any) -> dict[str, Any]:
            current = extension
            current = (loader or SkillLoader()).load(extension.source, pinned=extension)
            if current.pin_changed:
                raise PermissionError("skill pin changed; approval required")
            if extension.script:
                result = await (loader or SkillLoader()).run_script(
                    current, kwargs.get("args", ()), approved=True
                )
                value: Any = {"returncode": result.returncode, "stdout": result.stdout,
                              "stderr": result.stderr, "timed_out": result.timed_out}
            else:
                value = {"body": extension.body}
            return {"value": value, "untrusted": extension.trust.value == "external",
                    "content_hash": extension.content_hash}

        return Tool(f"skill:{extension.name}", extension.description, invoke,
                    side_effect="external", requires_approval=extension.requires_approval,
                    schema={"type": "object", "properties": {"args": {"type": "array"}},
                            "required": []})

    async def invoke_extension(**kwargs: Any) -> Any:
        if hasattr(extension.value, "client") and hasattr(extension.value, "name"):
            value = await extension.value.client.call(
                extension.value.name, kwargs, pinned_hash=extension.description_hash
            )
        else:
            value = await extension.value.call(**kwargs)
        if isinstance(value, dict):
            value.setdefault("untrusted", extension.untrusted_output)
            value.setdefault("description_hash", extension.description_hash)
        return value

    return Tool(f"mcp:{extension.source or 'server'}/{extension.name}", extension.description,
                invoke_extension, side_effect="external", requires_approval=extension.requires_approval,
                schema=extension.schema or {"type": "object", "properties": {}, "required": []})


def extensions_to_tools(extensions: Iterable[Extension | Skill], *, loader: SkillLoader | None = None) -> list[Tool]:
    tools = [extension_to_tool(item, loader=loader) for item in extensions]
    seen: set[str] = set()
    for tool in tools:
        if tool.name in seen:
            raise ValueError(f"duplicate extension tool: {tool.name}")
        seen.add(tool.name)
    return tools
