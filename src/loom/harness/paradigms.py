"""Governed, explicit agent-paradigm presets.

The presets in this module are thin orchestration layers over the same
``AgentLoop`` used by the regular harness presets.  They deliberately share a
journal and usage ledger across all stages of a run.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from loom.core.budget import Budget, UsageLedger
from loom.core.loop import AgentLoop, CoreJournal, LoopResult
from loom.core.middleware import MiddlewareStack
from loom.core.policy import Policy, PolicyMode
from loom.core.registry import ToolRegistry
from loom.core.tools import Tool
from loom.core.types import StopReason
from loom.middleware.planning import Plan, PlanningMiddleware


@dataclass
class ParadigmAgent:
    """A small facade exposing the governed loop and paradigm audit state."""

    loop: AgentLoop
    paradigm: str
    max_steps: int | None = None

    @property
    def journal(self) -> CoreJournal:
        return self.loop.journal

    @property
    def ledger(self) -> UsageLedger:
        return self.loop.ledger

    @property
    def model(self):
        return self.loop.model

    async def run(self, prompt: str):
        try:
            result = await self.loop.run(prompt)
        except (KeyError, TypeError, ValueError) as exc:
            self.journal.append("observation", error=str(exc))
            result = LoopResult(output=str(exc), usage=self.ledger.usage,
                                stop_reason=StopReason(code="invalid_model_output", message=str(exc)))
        _attach_trace(result, self.journal)
        return result

    async def resume(self, pause_token: str, *, approve: bool, reason: str = ""):
        result = await self.loop.resume(pause_token, approve=approve, reason=reason)
        _attach_trace(result, self.journal)
        return result

    def run_sync(self, prompt: str):
        import asyncio
        return asyncio.run(self.run(prompt))


def _attach_trace(result: Any, journal: CoreJournal) -> None:
    """Expose a stable trace on loop results without changing core semantics."""
    if isinstance(result, LoopResult):
        result.paradigm_events = journal.snapshot()


def _effective_budget(budget: Budget | None, max_steps: int | None) -> Budget:
    source = budget or Budget()
    if max_steps is None or (source.steps is not None and source.steps <= max_steps):
        return source
    values = dict(source.__dict__)
    values["steps"] = max_steps
    return Budget(**values)


def _make_agent(
    model,
    tools: Iterable[Tool],
    *,
    budget: Budget | None,
    max_steps: int | None,
    policy: Policy | PolicyMode,
    middleware: Iterable[Any],
    journal: CoreJournal | None = None,
    ledger: UsageLedger | None = None,
    paradigm: str,
) -> ParadigmAgent:
    selected = policy if isinstance(policy, Policy) else Policy(policy)
    shared_journal = journal or CoreJournal()
    shared_ledger = ledger or UsageLedger(_effective_budget(budget, max_steps))
    stack = MiddlewareStack([item for item in middleware if item is not None])
    selected_tools = list(tools)
    for item in stack.items:
        selected_tools.extend(getattr(item, "tools", ()))
    loop = AgentLoop(
        model, ToolRegistry(selected_tools), policy=selected, ledger=shared_ledger,
        middleware=stack, journal=shared_journal,
    )
    return ParadigmAgent(loop, paradigm, max_steps)


class _ReactJournalMiddleware:
    """Record explicit model thoughts, actions, and observations."""

    name = "react_journal"

    def __init__(self, journal: CoreJournal):
        self.journal = journal

    async def before_run(self, context, prompt):
        self.journal.append("thought", text=prompt)

    async def before_model(self, context, request):
        return None

    async def on_model_call(self, context, request, call):
        events = await call(request)
        for event in events:
            if event.kind == "text":
                self.journal.append("thought", text=event.text)
            elif event.kind == "tool_call":
                self.journal.append("action", name=event.tool_name, args=dict(event.tool_args))
        return events

    async def after_run(self, context, result):
        for event in reversed(self.journal.events):
            if event["kind"] == "tool_outcome":
                self.journal.append("observation", call_id=event["call_id"], output=event["output"])
                break


class _JournalMiddleware:
    def __init__(self, journal: CoreJournal):
        self.journal = journal

    async def before_run(self, context, prompt):
        return None

    async def before_model(self, context, request):
        return None

    async def on_model_call(self, context, request, call):
        return await call(request)

    async def after_run(self, context, result):
        return None


def react_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT,
                middleware=(), max_steps: int | None = 10):
    """Build a ReAct agent with explicit thought/action/observation journaling.

    ``simple_agent`` is an implicit loop with no extra trajectory contract;
    this preset adds an auditable explicit trace and a hard ``max_steps``.
    """
    journal = CoreJournal()
    agent = _make_agent(model, tools, budget=budget, max_steps=max_steps,
                        policy=policy, middleware=(), journal=journal,
                        paradigm="react")
    agent.loop.middleware = MiddlewareStack([
        _ReactJournalMiddleware(journal), *[item for item in middleware if item is not None]
    ])
    return agent


def _parse_plan(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, Plan):
        return [step.dump() for step in value.steps]
    if isinstance(value, str):
        value = json.loads(value)
    if isinstance(value, dict):
        value = value.get("steps", [])
    if not isinstance(value, list):
        raise ValueError("planner must return a list of plan steps")
    return [{"id": str(item["id"]), "title": str(item["title"]),
             "detail": str(item.get("detail", ""))} for item in value]


async def _call_maybe_async(fn, *args):
    value = fn(*args)
    if hasattr(value, "__await__"):
        value = await value
    return value


@dataclass
class PlanExecuteAgent(ParadigmAgent):
    planning: PlanningMiddleware | None = None
    planner: Callable[[str], Any] | None = None
    approve_plan: Callable[[Plan], Any] | None = None
    max_replans: int = 0

    async def run(self, prompt: str):
        plan_data = await _call_maybe_async(self.planner, prompt) if self.planner else None
        if plan_data is None:
            plan_data = [{"id": "task", "title": prompt}]
        try:
            plan = self.planning.write_plan(_parse_plan(plan_data))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            self.journal.append("plan_rejected", reason=str(exc))
            return LoopResult(output=str(exc), usage=self.ledger.usage,
                              stop_reason=None, events=())
        approved = True if self.approve_plan is None else await _call_maybe_async(self.approve_plan, self.planning.plan)
        self.journal.append("plan_approval", version=plan["version"], approved=bool(approved))
        if not approved:
            return LoopResult(output="plan approval rejected", usage=self.ledger.usage,
                              stop_reason=None, events=())
        result = await self.loop.run(f"Execute this approved plan for: {prompt}\n{json.dumps(plan)}")
        _attach_trace(result, self.journal)
        return result


def plan_execute_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT,
                       middleware=(), planner: Callable[[str], Any] | None = None,
                       approve_plan: Callable[[Plan], Any] | None = None,
                       max_replans: int = 1):
    """Build a governed plan-then-execute preset.

    ``planner`` is injectable for deterministic plans; when omitted, one
    single-step plan is created.  Replanning is bounded by ``max_replans`` and
    all plan/execution events use one journal and ledger.
    """
    journal = CoreJournal()
    planning = PlanningMiddleware(journal=journal)
    agent = _make_agent(model, tools, budget=budget, max_steps=None,
                        policy=policy, middleware=[planning, *middleware],
                        journal=journal, paradigm="plan_execute")
    return PlanExecuteAgent(agent.loop, agent.paradigm, None, planning, planner,
                            approve_plan, max_replans)


@dataclass
class ReflexionAgent(ParadigmAgent):
    evaluator: Callable[[str, Any], Any] | None = None
    max_retries: int = 2

    async def run(self, prompt: str):
        reflection = ""
        for attempt in range(self.max_retries + 1):
            current = prompt if not reflection else f"{prompt}\nPrevious reflection: {reflection}"
            self.journal.append("attempt", number=attempt)
            result = await self.loop.run(current)
            output = getattr(result, "output", "")
            if self.evaluator is None:
                self.journal.append("evaluation", attempt=attempt, passed=True, reason="no evaluator configured")
                _attach_trace(result, self.journal)
                return result
            verdict = await _call_maybe_async(self.evaluator, prompt, output)
            passed, reason = _evaluation(verdict)
            self.journal.append("evaluation", attempt=attempt, passed=passed, reason=reason)
            if passed:
                _attach_trace(result, self.journal)
                return result
            reflection = reason or "revise the previous attempt"
            self.journal.append("reflection", attempt=attempt, text=reflection)
        self.journal.append("reflexion_exhausted", max_retries=self.max_retries)
        return result


def _evaluation(value: Any) -> tuple[bool, str]:
    if isinstance(value, tuple):
        return bool(value[0]), str(value[1]) if len(value) > 1 else ""
    if isinstance(value, dict):
        return bool(value.get("passed", value.get("ok", False))), str(value.get("reason", ""))
    return bool(value), ""


def reflexion_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT,
                    middleware=(), evaluator=None, max_retries: int = 2):
    """Build an execute-evaluate-reflect-retry agent with shared governance."""
    journal = CoreJournal()
    agent = _make_agent(model, tools, budget=budget, max_steps=None,
                        policy=policy, middleware=[_JournalMiddleware(journal), *middleware],
                        journal=journal, paradigm="reflexion")
    return ReflexionAgent(agent.loop, agent.paradigm, None, evaluator, max_retries)


@dataclass
class DebateAgent(ParadigmAgent):
    perspectives: Sequence[str] = ()
    judge: Callable[[str, Sequence[str]], Any] | None = None
    max_rounds: int = 2

    async def run(self, prompt: str):
        views: list[str] = []
        for round_number in range(self.max_rounds):
            self.journal.append("round", number=round_number)
            for perspective in self.perspectives:
                result = await self.loop.run(f"Debate as {perspective}: {prompt}")
                view = getattr(result, "output", "")
                views.append(view)
                self.journal.append("viewpoint", round=round_number, perspective=perspective, text=view)
        decision = await _call_maybe_async(self.judge, prompt, views) if self.judge else (views[-1] if views else "")
        self.journal.append("verdict", rounds=self.max_rounds, decision=decision)
        return LoopResult(output=str(decision), usage=self.ledger.usage, events=())


def debate_agent(*, model, tools=(), budget=None, policy=PolicyMode.DEFAULT,
                 middleware=(), perspectives=("pro", "con"), judge=None,
                 max_rounds: int = 2):
    """Build a multi-perspective debate with a bounded host verdict."""
    journal = CoreJournal()
    agent = _make_agent(model, tools, budget=budget, max_steps=None,
                        policy=policy, middleware=[_JournalMiddleware(journal), *middleware],
                        journal=journal, paradigm="debate")
    return DebateAgent(agent.loop, agent.paradigm, None, tuple(perspectives), judge, max_rounds)


__all__ = ["DebateAgent", "ParadigmAgent", "PlanExecuteAgent", "ReflexionAgent",
           "debate_agent", "plan_execute_agent", "react_agent", "reflexion_agent"]
