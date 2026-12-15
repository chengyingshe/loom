"""Public Agent API and small factory."""
from typing import Any

from .budget import Budget, UsageLedger
from .loop import AgentLoop, CoreJournal
from .model import Model
from .policy import Policy, PolicyMode
from .registry import ToolRegistry
from .tools import Tool


class Agent:
    def __init__(self, loop: AgentLoop): self.loop = loop
    async def run(self, prompt: str): return await self.loop.run(prompt)
    async def resume(self, pause_token: str, *, approve: bool, reason: str = ""): return await self.loop.resume(pause_token, approve=approve, reason=reason)
    async def live_rerun(self): return await self.loop.live_rerun()
    def run_sync(self, prompt: str):
        import asyncio
        return asyncio.run(self.run(prompt))

    def as_tool(self, *, name: str | None = None, description: str | None = None,
                budget: Budget | None = None, tools: list[Tool] | None = None,
                read_only: bool = True, allowlist: set[str] | None = None,
                max_depth: int = 3, depth: int = 0, parent_ledger: UsageLedger | None = None) -> Tool:
        """Expose this agent as a constrained, structured-result tool.

        Each invocation creates a fresh loop, context, message history, and
        ledger.  Read-only delegation is the safe default; callers must opt
        in before write tools can be reached by a child agent.
        """
        child_tools = list(tools if tools is not None else self.loop.registry._tools.values())
        if read_only:
            child_tools = [item for item in child_tools if item.side_effect == "read"]
        if allowlist is not None:
            child_tools = [item for item in child_tools if item.name in allowlist]
        child_budget = budget or Budget(steps=20)
        parent = self

        async def delegate(task: str) -> dict[str, Any]:
            if depth >= max_depth:
                return {"status": "error", "output": "", "usage": None,
                        "stop_reason": {"code": "recursion_depth_exceeded"},
                        "artifacts": {}, "journal_digest": "", "error": "recursion depth exceeded"}
            from .policy import Policy
            effective_budget = Budget(
                steps=min_non_none(child_budget.steps, remaining(parent.loop.ledger.budget.steps, parent.loop.ledger.steps)),
                tokens=min_non_none(child_budget.tokens, remaining(parent.loop.ledger.budget.tokens, parent.loop.ledger.usage.input_tokens + parent.loop.ledger.usage.output_tokens)),
                cost=min_non_none(child_budget.cost, remaining(parent.loop.ledger.budget.cost, parent.loop.ledger.usage.cost)),
                wall_s=child_budget.wall_s, per_tool=child_budget.per_tool,
                per_tool_wall_s=child_budget.per_tool_wall_s,
            )
            child = Agent(AgentLoop(
                parent.loop.model, ToolRegistry(child_tools),
                policy=Policy(parent.loop.policy.mode),
                 ledger=UsageLedger(effective_budget),
                 middleware=parent.loop.middleware.__class__(),
            ))
            try:
                result = await child.run(task)
            except Exception as exc:
                return {"status": "error", "output": "", "usage": None,
                        "stop_reason": None, "artifacts": {}, "journal_digest": child.loop.journal.digest(), "error": str(exc)}
            if hasattr(result, "pause_token"):
                return {"status": "denied", "output": "", "usage": None,
                        "stop_reason": {"code": "approval_required"},
                        "artifacts": dict(child.loop.context.artifacts),
                        "journal_digest": child.loop.journal.digest(),
                        "error": {"code": "approval_required", "message": "child tool requires parent approval"}}
            if parent_ledger is not None:
                try:
                    parent_ledger.reconcile_child(child.loop.ledger)
                except Exception as exc:
                    return {"status": "stopped", "output": "", "usage": child.loop.ledger.usage.model_dump(),
                            "stop_reason": {"code": "tokens_exceeded", "message": str(exc)},
                            "artifacts": dict(child.loop.context.artifacts), "journal_digest": child.loop.journal.digest(), "error": str(exc)}
            return {
                "status": "success" if result.stop_reason is None else "stopped",
                "output": result.output,
                "usage": result.usage.model_dump() if result.usage else None,
                "stop_reason": result.stop_reason.model_dump() if result.stop_reason else None,
                "artifacts": dict(child.loop.context.artifacts),
                "journal_digest": child.loop.journal.digest(),
                "error": None,
            }

        return Tool(name=name or f"{type(self).__name__.lower()}_delegate",
                    description=description or "Delegate a task to a constrained sub-agent.",
                     function=delegate, side_effect="read", requires_approval=not read_only,
                     schema={"type": "object", "properties": {"task": {"type": "string"}}, "required": ["task"]})


def remaining(limit: float | None, used: float) -> int | float | None:
    return None if limit is None else max(0, limit - used)


def min_non_none(left, right):
    if left is None:
        return right
    if right is None:
        return left
    return min(left, right)

def simple_agent(*, model: Model, tools: list[Tool] = (), budget: Budget | None = None, policy: Policy | PolicyMode = PolicyMode.DEFAULT, output_validator=None, journal: CoreJournal | None = None, prepare=None) -> Agent:
    selected = policy if isinstance(policy, Policy) else Policy(policy)
    return Agent(AgentLoop(model, ToolRegistry(list(tools)), policy=selected, ledger=UsageLedger(budget or Budget()), output_validator=output_validator, journal=journal, prepare=prepare))
