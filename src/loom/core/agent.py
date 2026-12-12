"""Public Agent API and small factory."""
from typing import Any
from .budget import Budget, UsageLedger
from .loop import AgentLoop
from .model import Model
from .policy import Policy, PolicyMode
from .registry import ToolRegistry
from .tools import Tool

class Agent:
    def __init__(self, loop: AgentLoop): self.loop = loop
    async def run(self, prompt: str): return await self.loop.run(prompt)
    async def resume(self, pause_token: str, *, approve: bool, reason: str = ""): return await self.loop.resume(pause_token, approve=approve, reason=reason)
    def run_sync(self, prompt: str):
        import asyncio
        return asyncio.run(self.run(prompt))

def simple_agent(*, model: Model, tools: list[Tool] = (), budget: Budget | None = None, policy: Policy | PolicyMode = PolicyMode.DEFAULT) -> Agent:
    selected = policy if isinstance(policy, Policy) else Policy(policy)
    return Agent(AgentLoop(model, ToolRegistry(list(tools)), policy=selected, ledger=UsageLedger(budget or Budget())))
