"""Extension discovery and three-level trust enforcement."""
from __future__ import annotations

import hashlib
import importlib.metadata
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class TrustLevel(StrEnum):
    BUILTIN = "builtin"
    CATALOG = "catalog"
    EXTERNAL = "external"

@dataclass(frozen=True)
class Extension:
    name: str
    kind: str
    value: Any
    description: str = ""
    trust: TrustLevel = TrustLevel.EXTERNAL
    scope: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    requires_approval: bool = False
    description_hash: str = ""
    source: str = ""
    schema: dict[str, Any] | None = None

    def __post_init__(self):
        # Callers may deserialize manifests as strings; normalize before any
        # trust-sensitive checks so string values cannot bypass catalog gates.
        object.__setattr__(self, "trust", TrustLevel(self.trust))
        digest = hashlib.sha256(self.description.encode()).hexdigest()
        if not self.description_hash:
            object.__setattr__(self, "description_hash", digest)
        if self.trust == TrustLevel.EXTERNAL and not self.requires_approval:
            object.__setattr__(self, "requires_approval", True)

    @property
    def untrusted_output(self) -> bool:
        return self.trust == TrustLevel.EXTERNAL

    def verify_description(self, description: str) -> bool:
        return hashlib.sha256(description.encode()).hexdigest() == self.description_hash

@dataclass
class ExtensionRegistry:
    catalog: dict[str, dict[str, Any]] = field(default_factory=dict)
    _items: dict[tuple[str, str], Extension] = field(default_factory=dict)

    def register(self, extension: Extension) -> Extension:
        key = (extension.kind, extension.name)
        previous = self._items.get(key)
        rank = {TrustLevel.EXTERNAL: 0, TrustLevel.CATALOG: 1, TrustLevel.BUILTIN: 2}
        if previous is not None and rank[extension.trust] > rank[previous.trust]:
            raise PermissionError("extension trust upgrade requires explicit replacement")
        if extension.trust == TrustLevel.CATALOG:
            entry = self.catalog.get(extension.name)
            if entry is None:
                raise PermissionError(f"extension not in catalog: {extension.name}")
            allowed = set(entry.get("permissions", ()))
            if not set(extension.permissions) <= allowed:
                raise PermissionError("extension permissions exceed catalog scope")
            scope = tuple(entry.get("scope", ()))
            if scope and not set(extension.scope) <= set(scope):
                raise PermissionError("extension scope exceeds catalog scope")
        self._items[key] = extension
        return extension

    def get(self, name: str, kind: str = "tool") -> Extension:
        try: return self._items[(kind, name)]
        except KeyError: raise KeyError(f"extension not registered: {kind}/{name}") from None

    def list(self) -> list[Extension]: return list(self._items.values())

    def discover(self, group: str = "loom.extensions") -> list[Extension]:
        found = []
        for ep in importlib.metadata.entry_points().select(group=group):
            loaded = ep.load()
            result = loaded(self) if callable(loaded) else loaded
            if result is not None: found.extend(result if isinstance(result, list) else [result])
        return found

    def manifest(self) -> list[dict[str, Any]]:
        return [{"name": x.name, "kind": x.kind, "trust": x.trust.value,
                 "requires_approval": x.requires_approval, "description_hash": x.description_hash,
                 "permissions": list(x.permissions), "scope": list(x.scope), "source": x.source}
                for x in self._items.values()]
