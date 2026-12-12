"""Agent loop: model turns, validated tool execution, and structured stops."""
import asyncio
from dataclasses import dataclass, field
from typing import Any
from .budget import UsageLedger
from .context import RunContext
from .errors import Deferred, PolicyDenied, BudgetExceeded
from .events import EventStream
from .middleware import MiddlewareStack
from .model import Model, ModelEvent, ModelRequest
from .policy import Policy
from .registry import ToolRegistry
from .types import Action, StopReason

@dataclass(frozen=True)
class DeferredToolRequest:
    name: str
    validated_args: dict[str, Any]
    action: Action

@dataclass(frozen=True)
class DeferredToolRequests:
    requests: list[DeferredToolRequest]
    validated_args: list[dict[str, Any]]
    pause_token: str
    resume: Any = None

@dataclass
class LoopResult:
    output: str = ""
    usage: Any = None
    stop_reason: StopReason | None = None
    events: tuple[Any, ...] = ()

class AgentLoop:
    def __init__(self, model: Model, registry: ToolRegistry, *, policy: Policy | None = None,
                 ledger: UsageLedger | None = None, context: RunContext | None = None,
                 middleware: MiddlewareStack | None = None):
        self.model, self.registry = model, registry
        self.policy, self.ledger = policy or Policy(), ledger or UsageLedger(__import__('loom').Budget()),
        self.context, self.middleware = context or RunContext(), middleware or MiddlewareStack()
        self.messages: list[dict[str, Any]] = []
        self._pending: dict[str, list[DeferredToolRequest]] = {}
        self._turn = 0

    async def run(self, prompt: str) -> LoopResult | DeferredToolRequests:
        self.context.emit("agent", "run_started", prompt=prompt)
        await self.middleware.before_run(self.context, prompt)
        self.messages.append({"role": "user", "content": prompt})
        self.context.emit("message", "user", content=prompt)
        try:
            result = await self._run_loop()
        except BudgetExceeded as exc:
            result = self._stopped(exc.stop_reason)
        except PolicyDenied as exc:
            result = self._stopped(StopReason(code="policy_denied", message=exc.reason))
        await self.middleware.after_run(self.context, result)
        return result

    async def resume(self, token: str, *, approve: bool, reason: str = "") -> LoopResult:
        pending = self._pending.pop(token)
        try:
            if not approve:
                self.messages.extend({"role": "tool", "content": f"rejected: {reason}"} for _ in pending)
            else:
                outputs = await self._execute(pending)
                self.messages.extend({"role": "tool", "content": str(x)} for x in outputs)
            result = await self._run_loop()
        except BudgetExceeded as exc:
            result = self._stopped(exc.stop_reason)
        except PolicyDenied as exc:
            result = self._stopped(StopReason(code="policy_denied", message=exc.reason))
        await self.middleware.after_run(self.context, result)
        return result

    async def _run_loop(self) -> LoopResult | DeferredToolRequests:
        while True:
            self._turn += 1
            self.context.emit("turn", "started", number=self._turn)
            self.ledger.reserve_step()
            request = ModelRequest(self.messages, self.registry.schemas())
            await self.middleware.before_model(self.context, request)
            async def complete(req):
                return [event async for event in self.model.complete(req)]
            events = await self.middleware.model_call(self.context, request, complete)
            for event in events:
                if event.input_tokens or event.output_tokens or event.cost:
                    self.ledger.add_tokens(event.input_tokens, event.output_tokens)
                    self.ledger.usage.cost += event.cost
            await self.middleware.after_model(self.context, events)
            calls = [e for e in events if e.kind == "tool_call"]
            if not calls and any(e.kind == "exhausted" for e in events):
                return self._stopped(StopReason(code="model_exhausted", message="scripted model exhausted"))
            if calls:
                pending: list[DeferredToolRequest] = []
                immediate: list[DeferredToolRequest] = []
                for event in calls:
                    tool = self.registry.get(event.tool_name or "")
                    try:
                        args = tool.validate_args(dict(event.tool_args))
                    except ValueError as exc:
                        self.messages.append({"role": "tool", "content": f"ModelRetry: {exc}"})
                        continue
                    action = Action(kind="tool", name=tool.name, args={**args, "side_effect": tool.side_effect})
                    policy_decision = self.policy.check(action)
                    if policy_decision == "deny":
                        raise PolicyDenied(f"tool denied: {tool.name}")
                    decision = "require_approval" if tool.requires_approval else policy_decision
                    item = DeferredToolRequest(tool.name, args, action)
                    (pending if decision == "require_approval" else immediate).append(item)
                if pending:
                    token = self.context.make_id(); self._pending[token] = pending
                    for item in pending:
                        self.context.emit("tool", "approval_required", name=item.name, validated_args=item.validated_args)
                    return DeferredToolRequests(pending, [p.validated_args for p in pending], token, self.resume)
                outputs = await self._execute(immediate)
                self.messages.extend({"role": "tool", "content": str(x)} for x in outputs)
                continue
            text = "".join(e.text for e in events if e.kind == "text")
            if text:
                self.context.emit("message", "text", text=text)
            result = LoopResult(output=text, usage=self.ledger.usage, events=self.context.events.events)
            return result

    def _stopped(self, reason: StopReason) -> LoopResult:
        return LoopResult(output=reason.message or reason.code, usage=self.ledger.usage,
                          stop_reason=reason, events=self.context.events.events)

    async def _execute(self, items: list[DeferredToolRequest]) -> list[Any]:
        async def one(item: DeferredToolRequest) -> Any:
            self.ledger.reserve_step(item.name)
            self.context.emit("tool", "started", name=item.name, args=item.validated_args)
            result = await self.registry.get(item.name).call(**item.validated_args)
            self.context.emit("tool", "completed", name=item.name)
            return result
        return await asyncio.gather(*(one(item) for item in items))
