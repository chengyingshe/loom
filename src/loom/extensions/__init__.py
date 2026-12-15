"""LOOM extension protocol, trust registry, MCP and Skills adapters."""
from .adapters import extension_to_tool, extensions_to_tools
from .mcp import MCPClient, MCPServer
from .registry import Extension, ExtensionRegistry, TrustLevel
from .skills import Skill, SkillLoader

__all__ = [
    "Extension",
    "ExtensionRegistry",
    "MCPClient",
    "MCPServer",
    "Skill",
    "SkillLoader",
    "TrustLevel",
    "extension_to_tool",
    "extensions_to_tools",
]
