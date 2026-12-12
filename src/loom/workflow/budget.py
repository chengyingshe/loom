"""Deterministic workflow budget reservation and settlement ledger."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

@dataclass
class BudgetLedger:
    limits: dict[str, float | int | None] = field(default_factory=dict)
    used: dict[str, float | int] = field(default_factory=dict)
    reserved: dict[str, float | int] = field(default_factory=dict)

    def __init__(self, budget: Any = None):
        self.limits = {}
        if budget is not None:
            for src, dst in (("max_steps", "steps"), ("max_tokens", "tokens"), ("max_cost_usd", "cost"), ("max_wall_s", "wall_s")):
                value = getattr(budget, src, None)
                if value is not None: self.limits[dst] = value
            self.limits["per_tool"] = getattr(budget, "per_tool", {})
        self.used, self.reserved = {}, {}

    def reserve(self, amount: dict[str, float | int], key: str = "") -> str:
        for name, value in amount.items():
            limit = self.limits.get(name)
            if limit is not None and not isinstance(limit, dict) and self.used.get(name, 0) + self.reserved.get(name, 0) + value > limit:
                raise BudgetExceeded(name)
        for name, value in amount.items(): self.reserved[name] = self.reserved.get(name, 0) + value
        return key

    def settle(self, amount: dict[str, float | int], key: str = "") -> None:
        for name, value in amount.items():
            self.reserved[name] = max(0, self.reserved.get(name, 0) - value)
            self.used[name] = self.used.get(name, 0) + value

    def snapshot(self) -> dict[str, Any]:
        return {"limits": self.limits, "used": self.used, "reserved": self.reserved}

    @classmethod
    def restore(cls, data: dict[str, Any]) -> "BudgetLedger":
        obj = cls(); obj.limits, obj.used, obj.reserved = data["limits"], data["used"], data["reserved"]; return obj

class BudgetExceeded(RuntimeError):
    def __init__(self, resource: str): super().__init__(f"budget exceeded: {resource}")
