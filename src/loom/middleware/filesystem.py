"""Virtual filesystem memory with strict workspace confinement."""
from pathlib import PurePosixPath


class PathTraversalError(ValueError): pass
class VirtualFileSystem:
    def __init__(self): self._files = {}
    def _path(self, path):
        p = PurePosixPath("/" + str(path))
        if ".." in PurePosixPath(str(path)).parts: raise PathTraversalError(path)
        return str(p)
    def write(self, path, content): self._files[self._path(path)] = str(content)
    def read(self, path): return self._files[self._path(path)]
    def exists(self, path): return self._path(path) in self._files
    def list(self): return sorted(self._files)
class FilesystemMiddleware:
    name = "filesystem"
    def __init__(self, fs=None): self.fs = fs or VirtualFileSystem()
    async def on_model_call(self, context, request, call):
        getattr(context, "values", context.metadata)["filesystem"] = self.fs
        return await call(request)
