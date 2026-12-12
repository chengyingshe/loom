"""Planning middleware: exposes a small todo list to the run context."""
class PlanningMiddleware:
    name = "planning"
    def __init__(self, todos=()): self.todos = list(todos)
    async def on_model_call(self, context, request, call):
        getattr(context, "values", context.metadata)["todos"] = self.todos
        return await call(request)
