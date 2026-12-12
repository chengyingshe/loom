"""Usage accounting hook."""
class UsageMiddleware:
    name = "usage"
    async def on_model_call(self, context, request, call):
        response = await call(request)
        getattr(context, "values", context.metadata).setdefault("model_calls", 0)
        getattr(context, "values", context.metadata)["model_calls"] += 1
        return response
