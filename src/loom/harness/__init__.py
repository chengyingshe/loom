"""Official harness presets."""
from loom.core.agent import Agent
from loom.core.loop import AgentLoop
from loom.core.registry import ToolRegistry
from loom.core.budget import Budget, UsageLedger
from loom.core.policy import Policy, PolicyMode
from loom.middleware import MiddlewareStack, PlanningMiddleware, FilesystemMiddleware, SummarizationMiddleware, UsageMiddleware

def _build(model, tools=(), budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    selected = policy if isinstance(policy, Policy) else Policy(policy)
    stack = MiddlewareStack([PlanningMiddleware(), FilesystemMiddleware(), SummarizationMiddleware(), UsageMiddleware(), *middleware])
    return Agent(AgentLoop(model, ToolRegistry(list(tools)), policy=selected, ledger=UsageLedger(budget or Budget()), middleware=stack))

def simple_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

def deep_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT, workspace=None, middleware=()):
    return _build(model, tools, budget, policy, middleware)

def research_agent(*, model, tools=(), sources=(), budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

def coding_agent(*, model, tools=(), sandbox=None, budget=None, policy=PolicyMode.DEFAULT, middleware=()):
    return _build(model, tools, budget, policy, middleware)

__all__ = ["simple_agent", "deep_agent", "research_agent", "coding_agent"]
