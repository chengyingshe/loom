"""Official harness presets."""
from loom.core.agent import Agent
from loom.core.loop import AgentLoop
from loom.core.registry import ToolRegistry
from loom.core.budget import Budget, UsageLedger
from loom.core.policy import Policy, PolicyMode
from loom.middleware import MiddlewareStack, PlanningMiddleware, FilesystemMiddleware, SummarizationMiddleware, UsageMiddleware, SubagentsMiddleware

def _build(model, tools=(), budget=None, policy=PolicyMode.DEFAULT, middleware=(), *, workspace=None, subagents=()):
    selected = policy if isinstance(policy, Policy) else Policy(policy)
    stack = MiddlewareStack([item for item in [PlanningMiddleware(), FilesystemMiddleware(workspace) if workspace is not None else FilesystemMiddleware(), SummarizationMiddleware(), UsageMiddleware(), SubagentsMiddleware(subagents) if subagents else None, *middleware] if item is not None])
    selected_tools = list(tools)
    for item in stack.items:
        selected_tools.extend(getattr(item, "tools", ()))
    return Agent(AgentLoop(model, ToolRegistry(selected_tools), policy=selected, ledger=UsageLedger(budget or Budget()), middleware=stack))

def simple_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

def deep_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT, workspace=None, subagents=(), middleware=()):
    return _build(model, tools, budget, policy, middleware, workspace=workspace, subagents=subagents)

def research_agent(*, model, tools=(), sources=(), budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

def coding_agent(*, model, tools=(), sandbox=None, budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

__all__ = ["simple_agent", "deep_agent", "research_agent", "coding_agent"]
