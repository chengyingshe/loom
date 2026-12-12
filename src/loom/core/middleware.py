"""Small middleware pipeline with four lifecycle hooks."""
from typing import Any, Awaitable, Callable

Hook = Callable[..., Any]

class Middleware:
    async def before_run(self, context: Any, prompt: str) -> None: pass
    async def before_model(self, context: Any, request: Any) -> None: pass
    async def after_model(self, context: Any, response: Any) -> None: pass
    async def after_run(self, context: Any, result: Any) -> None: pass

async def invoke(hook: Hook, *args: Any) -> Any:
    value = hook(*args)
    if isinstance(value, Awaitable):
        return await value
    return value

class MiddlewareStack:
    def __init__(self, items: list[Middleware] | None = None): self.items = items or []
    async def before_run(self, context: Any, prompt: str) -> None:
        for item in self.items: await invoke(item.before_run, context, prompt)
    async def before_model(self, context: Any, request: Any) -> None:
        for item in self.items: await invoke(item.before_model, context, request)
    async def after_model(self, context: Any, response: Any) -> None:
        for item in reversed(self.items): await invoke(item.after_model, context, response)
    async def after_run(self, context: Any, result: Any) -> None:
        for item in reversed(self.items): await invoke(item.after_run, context, result)
