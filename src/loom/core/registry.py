"""Explicit tool allowlist registry."""
from .tools import Tool


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools = {item.name: item for item in tools or []}

    def add(self, item: Tool) -> None:
        if item.name in self._tools:
            raise ValueError(f"duplicate tool: {item.name}")
        self._tools[item.name] = item

    def get(self, name: str) -> Tool:
        try: return self._tools[name]
        except KeyError: raise KeyError(f"tool not allowlisted: {name}") from None

    def schemas(self) -> list[dict]:
        return [{"name": t.name, "description": t.description, "parameters": t.schema,
                 "concurrency": t.concurrency} for t in self._tools.values()]
