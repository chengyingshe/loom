"""Structured exceptions raised by the runtime."""
from .types import StopReason


class LoomError(Exception):
    """Base class for expected LOOM failures."""

class PolicyDenied(LoomError):
    def __init__(self, reason: str = "action denied"):
        super().__init__(reason)
        self.reason = reason

class BudgetExceeded(LoomError):
    def __init__(self, stop_reason: StopReason):
        super().__init__(stop_reason.message or stop_reason.code)
        self.stop_reason = stop_reason

class Deferred(LoomError):
    """Execution is paused pending an external approval decision."""
    def __init__(self, request_id: str, action: object):
        super().__init__(f"approval required: {request_id}")
        self.request_id, self.action = request_id, action
