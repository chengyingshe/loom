"""Provider key rotation with simple circuit breaking and rate limiting."""
import time


class CircuitOpenError(RuntimeError): pass
class KeyPool:
    def __init__(self, keys, *, failures=3, cooldown_s=30):
        self.keys=list(keys); self.failures=failures; self.cooldown_s=cooldown_s; self._state={k:[0,0] for k in self.keys}; self._index=0
    def acquire(self):
        for _ in self.keys:
            key=self.keys[self._index % len(self.keys)]; self._index += 1; _count, opened=self._state[key]
            if not opened or time.monotonic()-opened >= self.cooldown_s: return key
        raise CircuitOpenError("all keys are circuit-open")
    def success(self,key): self._state[key]=[0,0]
    def failure(self,key):
        count,_=self._state[key]; self._state[key]=[count+1, time.monotonic() if count+1 >= self.failures else 0]
class KeyPoolMiddleware:
    name="keypool"
    def __init__(self,pool): self.pool=pool
    async def on_model_call(self, context, request, call):
        key=self.pool.acquire(); request.metadata = getattr(request, "metadata", {}) if hasattr(request,"metadata") else {}
        request.metadata["api_key"] = key
        try: result=await call(request)
        except Exception: self.pool.failure(key); raise
        else: self.pool.success(key); return result
