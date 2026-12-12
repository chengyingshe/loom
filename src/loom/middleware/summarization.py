"""Bounded history with reversible offload storage."""
class OffloadedHistory:
    def __init__(self): self._store = {}
    def put(self, messages):
        key = f"history-{len(self._store)+1}"; self._store[key] = list(messages); return key
    def get(self, key): return list(self._store[key])
class SummarizationMiddleware:
    name = "summarization"
    def __init__(self, max_messages=20, store=None): self.max_messages=max_messages; self.store=store or OffloadedHistory()
    async def on_model_call(self, context, request, call):
        if len(request.messages) > self.max_messages:
            key=self.store.put(request.messages[:-self.max_messages]); request.messages[:] = request.messages[-self.max_messages:]
            getattr(context, "values", context.metadata).setdefault("offloaded_history", []).append(key)
        return await call(request)
