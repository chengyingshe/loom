"""Middleware protocol and deterministic onion composition."""
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable
import inspect

@dataclass
class HookContext:
    values: dict[str, Any] = field(default_factory=dict)
    validated: bool = False

class Middleware:
    name = "middleware"
    async def on_model_call(self, context, request, call): return await call(request)
    async def on_reasoning(self, context, event, proceed): return await proceed(event)
    async def on_acting(self, context, action, proceed): return await proceed(action)
    async def on_check_permission(self, context, action, proceed): return await proceed(action)

async def invoke(value):
    return await value if inspect.isawaitable(value) else value

class MiddlewareStack:
    def __init__(self, items=()):
        by_name = {}
        for item in items:
            by_name[item.name] = item
        self.items = list(by_name.values())

    def add(self, item):
        self.items = [x for x in self.items if x.name != item.name] + [item]
        return self

    async def model_call(self, context, request, call):
        async def layer(index, req):
            if index == len(self.items): return await call(req)
            return await self.items[index].on_model_call(context, req, lambda r: layer(index + 1, r))
        return await layer(0, request)

    async def reasoning(self, context, event, terminal):
        async def layer(index, value):
            if index == len(self.items): return await terminal(value)
            return await self.items[index].on_reasoning(context, value, lambda v: layer(index + 1, v))
        return await layer(0, event)

    async def acting(self, context, action, terminal):
        async def layer(index, value):
            if index == len(self.items): return await terminal(value)
            return await self.items[index].on_acting(context, value, lambda v: layer(index + 1, v))
        return await layer(0, action)

    async def check_permission(self, context, action, terminal):
        # Permission is terminal-owned; middleware can observe or tighten only.
        async def layer(index, value):
            if index == len(self.items): return await terminal(value)
            return await self.items[index].on_check_permission(context, value, lambda v: layer(index + 1, v))
        return await layer(0, action)

    async def before_run(self, context, prompt):
        values = getattr(context, "values", None) or context.metadata
        values.setdefault("prompt", prompt)
        for item in self.items:
            hook = getattr(item, "before_run", None)
            if hook: await invoke(hook(context, prompt))
    async def before_model(self, context, request):
        for item in self.items:
            hook = getattr(item, "before_model", None)
            if hook: await invoke(hook(context, request))
    async def after_model(self, context, response):
        for item in reversed(self.items):
            hook = getattr(item, "after_model", None)
            if hook: await invoke(hook(context, response))
    async def after_run(self, context, result):
        for item in reversed(self.items):
            hook = getattr(item, "after_run", None)
            if hook: await invoke(hook(context, result))
