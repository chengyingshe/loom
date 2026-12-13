"""Typed workflow state and deterministic reducers."""
from __future__ import annotations
from copy import deepcopy
from typing import Any, Callable

Reducer = Callable[[Any, Any], Any]

def replace(old: Any, new: Any) -> Any: return new
def append(old: list, new: Any) -> list: return old + (new if isinstance(new, list) else [new])
def extend(old: list, new: list) -> list: return old + new
def sum_values(old: Any, new: Any) -> Any: return old + new
REDUCERS: dict[str, Reducer] = {"replace": replace, "append": append, "extend": extend, "sum": sum_values}

class StateStore:
    def __init__(self, initial: dict[str, Any] | None = None, reducers: dict[str, str] | None = None):
        self._values = deepcopy(initial or {})
        self._reducers = reducers or {}
    def snapshot(self) -> dict[str, Any]: return deepcopy(self._values)
    def get(self, key: str, default: Any = None) -> Any: return self._values.get(key, default)
    def apply(self, writes: dict[str, Any], *, allowed: set[str] | None = None) -> dict[str, Any]:
        for key, value in writes.items():
            if allowed is not None and key not in allowed:
                raise ValueError(f"undeclared state write: {key}")
            reducer = REDUCERS.get(self._reducers.get(key, "replace"))
            if reducer is None: raise ValueError(f"unknown reducer: {self._reducers[key]}")
            self._values[key] = reducer(self._values.get(key), value)
        return self.snapshot()

def build_state(spec, initial: dict[str, Any] | None = None) -> StateStore:
    return StateStore(initial, {name: field.reducer for name, field in spec.state.items()})
