"""Constrained sub-agent delegation middleware."""
from __future__ import annotations

from typing import Any

from loom.core.tools import Tool

from .protocol import Middleware


class SubagentsMiddleware(Middleware):
    """Expose configured agents as safe, structured delegation tools.

    The middleware only supplies read-only tools by default.  ``Agent.as_tool``
    creates a new loop for every call, so child history, context, and budget
    cannot leak into the parent run.
    """
    name = "subagents"

    def __init__(self, agents=(), *, read_only: bool = True, budget=None, parent_ledger=None):
        self.agents = tuple(agents)
        self.read_only = read_only
        self.budget = budget
        self.parent_ledger = parent_ledger
        self.tools: list[Tool] = [
            agent.as_tool(budget=budget, read_only=read_only, parent_ledger=parent_ledger) for agent in self.agents
        ]

    def tool_for(self, agent, **kwargs: Any) -> Tool:
        return agent.as_tool(budget=self.budget, read_only=self.read_only, parent_ledger=self.parent_ledger, **kwargs)


__all__ = ["SubagentsMiddleware"]
