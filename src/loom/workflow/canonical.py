"""Canonical serialization, hashing, and version migration for workflow specs."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from .spec import WorkflowSpec

CURRENT_SPEC_VERSION = 1
_MIGRATIONS: dict[tuple[int, int], Callable[[dict[str, Any]], dict[str, Any]]] = {}

def register_migration(source: int, target: int):
    def decorator(fn):
        _MIGRATIONS[(source, target)] = fn
        return fn
    return decorator

def migrate(data: dict[str, Any], target: int = CURRENT_SPEC_VERSION) -> dict[str, Any]:
    result = dict(data)
    version = int(result.get("spec_version", 1))
    while version < target:
        fn = _MIGRATIONS.get((version, version + 1))
        if fn is None:
            raise ValueError(f"no migration from spec version {version} to {version + 1}")
        result = fn(result)
        version += 1
        result["spec_version"] = version
    if version != target:
        raise ValueError(f"spec version {version} is newer than supported {target}")
    return result

def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _normalize(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [_normalize(x) for x in value]
    if isinstance(value, float):
        if value == 0: return 0
        return value
    return value

def canonical_dict(spec: WorkflowSpec | dict[str, Any]) -> dict[str, Any]:
    if isinstance(spec, WorkflowSpec):
        data = spec.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    else:
        data = migrate(spec)
    data.pop("layout", None)
    if "edges" in data and "nodes" in data:
        order = {node.get("id", ""): i for i, node in enumerate(data["nodes"])}
        data["edges"] = sorted(data["edges"], key=lambda e: (order.get(e.get("source", ""), 10**9), 0 if e.get("kind", "flow") == "retry" else 1, order.get(e.get("target", ""), 10**9)))
    data.setdefault("spec_version", 1)
    return _normalize(data)

def canonical_json(spec: WorkflowSpec | dict[str, Any]) -> bytes:
    return json.dumps(canonical_dict(spec), ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()

def spec_hash(spec: WorkflowSpec | dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(spec)).hexdigest()
