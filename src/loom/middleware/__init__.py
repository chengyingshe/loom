"""Composable middleware for LOOM agents.

Middleware is assembled in declaration order and runs as an onion: request
hooks run outer-to-inner, response hooks inner-to-outer.  The stack never
receives permission to rewrite validated tool arguments.
"""
from .protocol import Middleware, MiddlewareStack, HookContext
from .planning import PlanningMiddleware
from .filesystem import FilesystemMiddleware, VirtualFileSystem, PathTraversalError
from .summarization import SummarizationMiddleware, OffloadedHistory
from .usage import UsageMiddleware
from .keypool import KeyPoolMiddleware, KeyPool, CircuitOpenError
from .tracing import TracingMiddleware, TraceSink
from .subagents import SubagentsMiddleware

__all__ = ["Middleware", "MiddlewareStack", "HookContext", "PlanningMiddleware",
           "FilesystemMiddleware", "VirtualFileSystem", "PathTraversalError",
           "SummarizationMiddleware", "OffloadedHistory", "UsageMiddleware",
           "KeyPoolMiddleware", "KeyPool", "CircuitOpenError", "TracingMiddleware", "TraceSink",
           "SubagentsMiddleware"]
