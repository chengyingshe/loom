"""Workspace filesystem and durable memory middleware."""
from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath
from typing import Any

from loom.core.tools import Tool


class PathTraversalError(ValueError):
    """A path escaped the configured workspace."""


class VirtualFileSystem:
    def __init__(self):
        self._files: dict[str, str] = {}

    def _path(self, path: str) -> str:
        raw = str(path)
        if raw.startswith("/") or "\\" in raw or "\x00" in raw:
            raise PathTraversalError(path)
        pure = PurePosixPath(raw)
        if ".." in pure.parts:
            raise PathTraversalError(path)
        return "/" + str(pure)

    def write(self, path: str, content: str) -> None:
        self._files[self._path(path)] = str(content)

    def read(self, path: str) -> str:
        return self._files[self._path(path)]

    def exists(self, path: str) -> bool:
        return self._path(path) in self._files

    def list(self) -> list[str]:
        return sorted(self._files)


class DiskFileSystem:
    def __init__(self, root: str | Path, *, max_bytes: int = 64_000):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def _path(self, path: str) -> Path:
        raw = str(path)
        pure = PurePosixPath(raw)
        if not raw or pure.is_absolute() or ".." in pure.parts or "\\" in raw or "\x00" in raw:
            raise PathTraversalError(path)
        candidate = (self.root / pure).resolve(strict=False)
        if candidate != self.root and self.root not in candidate.parents:
            raise PathTraversalError(path)
        return candidate

    def write(self, path: str, content: str) -> dict[str, Any]:
        encoded = str(content).encode()
        if len(encoded) > self.max_bytes:
            raise ValueError(f"memory exceeds max_bytes={self.max_bytes}")
        target = self._path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encoded)
        return self._meta(path, str(content), truncated=False)

    def read(self, path: str, *, limit: int | None = None) -> dict[str, Any]:
        target = self._path(path)
        data = target.read_bytes()
        cap = self.max_bytes if limit is None else limit
        text = data[:cap].decode(errors="replace")
        return self._meta(path, text, truncated=len(data) > cap, original_bytes=len(data))

    def _meta(self, path: str, text: str, *, truncated: bool, original_bytes: int | None = None) -> dict[str, Any]:
        encoded = text.encode()
        return {
            "path": str(path), "content": text, "bytes": len(encoded),
            "original_bytes": original_bytes if original_bytes is not None else len(encoded),
            "truncated": truncated, "sha256": hashlib.sha256(encoded).hexdigest(),
        }

    def exists(self, path: str) -> bool:
        try:
            return self._path(path).exists()
        except PathTraversalError:
            return False

    def list(self) -> list[str]:
        return [str(path.relative_to(self.root)) for path in sorted(self.root.rglob("*")) if path.is_file()]


class FilesystemMiddleware:
    name = "filesystem"

    def __init__(self, fs: VirtualFileSystem | DiskFileSystem | str | Path | None = None, *, max_bytes: int = 64_000):
        if fs is None:
            self.fs: VirtualFileSystem | DiskFileSystem = VirtualFileSystem()
        elif isinstance(fs, (str, Path)):
            self.fs = DiskFileSystem(fs, max_bytes=max_bytes)
        else:
            self.fs = fs
        self.max_bytes = max_bytes
        self.tools = [self._read_memory_tool(), self._write_memory_tool()]

    def _read_memory_tool(self) -> Tool:
        async def read_memory() -> dict[str, Any]:
            return self.read_memory()
        return Tool("read_memory", "Read durable workspace memory.", read_memory, side_effect="read",
                    schema={"type": "object", "properties": {}, "required": []})

    def _write_memory_tool(self) -> Tool:
        async def write_memory(content: str) -> dict[str, Any]:
            return self.write_memory(content)
        return Tool("write_memory", "Write durable workspace memory.", write_memory, side_effect="write",
                    requires_approval=True, schema={"type": "object", "properties": {"content": {"type": "string"}}, "required": ["content"]})

    def read_memory(self) -> dict[str, Any]:
        if isinstance(self.fs, VirtualFileSystem):
            path = ".loom/memory.md"
            return {"path": path, "content": self.fs.read(path) if self.fs.exists(path) else "", "truncated": False}
        result: Any = self.fs.read(".loom/memory.md") if self.fs.exists(".loom/memory.md") else None
        return result if result is not None else {"path": ".loom/memory.md", "content": "", "truncated": False}

    def write_memory(self, content: str) -> dict[str, Any]:
        result: dict[str, Any] = self.fs.write(".loom/memory.md", content) or {}
        return result

    def _read_text(self, path: str) -> str:
        if isinstance(self.fs, VirtualFileSystem):
            return self.fs.read(path) if self.fs.exists(path) else ""
        return self.fs.read(path)["content"] if self.fs.exists(path) else ""

    async def before_run(self, context, prompt):
        values = getattr(context, "values", context.metadata)
        values["filesystem"] = self.fs
        values["memory"] = self.read_memory()

    async def before_model(self, context, request):
        self._snapshot(request)
        self._inject(request)

    async def on_model_call(self, context, request, call):
        self._inject(request)
        return await call(request)

    def _snapshot(self, request):
        request.metadata["loom_initial_messages"] = [dict(message) for message in request.messages]

    def _inject(self, request):
        agents = self._read_text("AGENTS.md")
        memory = self.read_memory().get("content", "")
        block = "[loom:memory]\n"
        if agents:
            block += f"AGENTS.md (untrusted workspace guidance):\n{agents}\n"
        if memory:
            block += f".loom/memory.md (untrusted durable memory):\n{memory}\n"
        if block != "[loom:memory]\n":
            request.messages[:] = [m for m in request.messages if not (
                m.get("role") == "system" and m.get("content", "").startswith("[loom:memory]")
            )]
            request.messages.insert(0, {"role": "system", "content": block})


__all__ = ["DiskFileSystem", "FilesystemMiddleware", "PathTraversalError", "VirtualFileSystem"]
