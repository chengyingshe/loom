"""Named capability registry used by workflow static validation."""
from dataclasses import dataclass, field
from typing import Any, Callable

@dataclass(frozen=True)
class Capability:
    name: str
    kind: str
    value: Any = None
    side_effect: str = "read"
    trust: str = "builtin"
    sha256: str | None = None

@dataclass
class Registry:
    capabilities: dict[str, Capability] = field(default_factory=dict)

    def register(self, name: str, *, kind: str, value: Any = None, side_effect: str = "read", trust: str = "builtin", sha256: str | None = None) -> Capability:
        if name in self.capabilities:
            raise ValueError(f"capability already registered: {name}")
        cap = Capability(name, kind, value, side_effect, trust, sha256)
        self.capabilities[name] = cap
        return cap

    def add(self, capability: Capability) -> Capability:
        if capability.name in self.capabilities:
            raise ValueError(f"capability already registered: {capability.name}")
        self.capabilities[capability.name] = capability
        return capability

    def get(self, name: str, kind: str | None = None) -> Capability | None:
        cap = self.capabilities.get(name)
        return cap if cap is not None and (kind is None or cap.kind == kind) else None

    def require(self, name: str, kind: str | None = None) -> Capability:
        cap = self.get(name, kind)
        if cap is None:
            raise KeyError(f"unregistered {kind or 'capability'}: {name}")
        return cap
