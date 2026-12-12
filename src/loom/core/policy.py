"""Three-state policy decisions and operating modes."""
from enum import StrEnum
from .types import Action, Decision

class PolicyMode(StrEnum):
    DEFAULT = "default"
    EXPLORE = "explore"
    DONT_ASK = "dont_ask"

class Policy:
    def __init__(self, mode: PolicyMode = PolicyMode.DEFAULT): self.mode = mode
    def check(self, action: Action) -> Decision:
        if self.mode is PolicyMode.EXPLORE and action.kind == "tool" and action.args.get("side_effect") not in (None, "read"):
            return "deny"
        if self.mode is PolicyMode.DONT_ASK and action.kind == "tool" and action.args.get("side_effect") not in (None, "read"):
            return "deny"
        if action.kind == "tool" and action.args.get("side_effect") == "external": return "require_approval"
        return "allow"
