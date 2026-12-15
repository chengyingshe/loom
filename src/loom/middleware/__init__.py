"""Composable middleware for LOOM agents.

Middleware is assembled in declaration order and runs as an onion: request
hooks run outer-to-inner, response hooks inner-to-outer.  The stack never
receives permission to rewrite validated tool arguments.
"""
from .filesystem import DiskFileSystem, FilesystemMiddleware, PathTraversalError, VirtualFileSystem
from .keypool import CircuitOpenError, KeyPool, KeyPoolMiddleware
from .planning import PlanningMiddleware
from .protocol import HookContext, Middleware, MiddlewareStack
from .subagents import SubagentsMiddleware
from .summarization import OffloadedHistory, SummarizationMiddleware
from .tracing import TraceSink, TracingMiddleware
from .usage import UsageMiddleware

__all__ = [
            "CircuitOpenError",
            "DiskFileSystem",
           "FilesystemMiddleware",
           "HookContext",
           "KeyPool",
           "KeyPoolMiddleware",
           "Middleware",
           "MiddlewareStack",
           "OffloadedHistory",
           "PathTraversalError",
           "PlanningMiddleware",
           "SubagentsMiddleware",
           "SummarizationMiddleware",
           "TraceSink",
           "TracingMiddleware",
           "UsageMiddleware",
           "VirtualFileSystem",
]
