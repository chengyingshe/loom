"""Tracing middleware with an intentionally tiny export interface."""
from dataclasses import dataclass, field


@dataclass
class TraceSink:
    events: list[dict] = field(default_factory=list)
    def emit(self, kind, **data): self.events.append({"kind":kind, **data})
    def export(self): return list(self.events)
class TracingMiddleware:
    name="tracing"
    def __init__(self,sink=None): self.sink=sink or TraceSink()
    async def on_model_call(self, context, request, call):
        self.sink.emit("model_call", messages=len(request.messages)); result=await call(request); self.sink.emit("model_result"); return result
