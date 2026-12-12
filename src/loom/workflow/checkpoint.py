"""Checkpoint store protocol and deterministic in-memory/file implementations."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Protocol

class CheckpointStore(Protocol):
    def save(self, run_id: str, snapshot: dict[str, Any]) -> str: ...
    def load(self, run_id: str) -> dict[str, Any] | None: ...
    def list(self, run_id: str) -> list[dict[str, Any]]: ...

class MemoryCheckpointStore:
    def __init__(self): self._items: dict[str, list[dict[str, Any]]] = {}
    def save(self, run_id, snapshot): self._items.setdefault(run_id, []).append(dict(snapshot)); return run_id
    def load(self, run_id):
        items = self._items.get(run_id, []); return dict(items[-1]) if items else None
    def list(self, run_id): return [dict(x) for x in self._items.get(run_id, [])]

class FileCheckpointStore:
    def __init__(self, root: str | Path): self.root = Path(root)
    def _path(self, run_id): return self.root / f"{run_id}.jsonl"
    def save(self, run_id, snapshot):
        self.root.mkdir(parents=True, exist_ok=True)
        with self._path(run_id).open("a", encoding="utf-8") as f: f.write(json.dumps(snapshot, sort_keys=True) + "\n")
        return run_id
    def list(self, run_id):
        path = self._path(run_id)
        if not path.exists(): return []
        return [json.loads(line) for line in path.read_text().splitlines() if line]
    def load(self, run_id):
        items = self.list(run_id); return items[-1] if items else None

def checkpoint_store(value: CheckpointStore | str | Path | None = None) -> CheckpointStore:
    if value is None: return MemoryCheckpointStore()
    if value == "memory": return MemoryCheckpointStore()
    if value == "file": return FileCheckpointStore(".loom-checkpoints")
    if isinstance(value, (str, Path)): return FileCheckpointStore(value)
    return value
