"""LOOM extension protocol, trust registry, MCP and Skills adapters."""
from .registry import Extension, ExtensionRegistry, TrustLevel
from .skills import Skill, SkillLoader
from .mcp import MCPClient, MCPServer

__all__ = [
    "Extension", "ExtensionRegistry", "TrustLevel", "Skill", "SkillLoader",
    "MCPClient", "MCPServer",
]
