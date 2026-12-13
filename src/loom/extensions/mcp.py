"""Dependency-free MCP JSON-RPC stdio client and server."""
from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from .registry import Extension, ExtensionRegistry, TrustLevel


@dataclass
class MCPClient:
    command: list[str]
    timeout: float = 30.0
    registry: ExtensionRegistry | None = None
    _proc: Any = None
    _next_id: int = 0

    async def connect(self):
        self._proc = await asyncio.create_subprocess_exec(*self.command,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        await self._request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                             "clientInfo": {"name": "loom", "version": "0.0.1"}})
        await self._request("notifications/initialized", {})
        return self

    async def _request(self, method, params):
        self._next_id += 1; ident = self._next_id
        self._proc.stdin.write((json.dumps({"jsonrpc":"2.0", "id":ident, "method":method, "params":params})+"\n").encode())
        await self._proc.stdin.drain()
        while True:
            line = await asyncio.wait_for(self._proc.stdout.readline(), self.timeout)
            if not line: raise RuntimeError("MCP server closed stdout")
            msg = json.loads(line)
            if msg.get("id") == ident:
                if "error" in msg: raise MCPError(msg["error"])
                return msg.get("result", {})

    async def discover(self) -> list[Extension]:
        result = await self._request("tools/list", {})
        items = []
        for item in result.get("tools", []):
            desc = item.get("description", "")
            ext = Extension(item["name"], "tool", _MCPTool(self, item["name"]), desc,
                            TrustLevel.EXTERNAL, description_hash=hashlib.sha256(desc.encode()).hexdigest(), source="mcp")
            if self.registry: self.registry.register(ext)
            items.append(ext)
        return items

    async def call(self, name: str, arguments: dict[str, Any], *, pinned_hash: str | None = None):
        tools = await self._request("tools/list", {})
        item = next((x for x in tools.get("tools", []) if x["name"] == name), None)
        if item is None: return {"error": {"code": "tool_not_found", "name": name}}
        actual = hashlib.sha256(item.get("description", "").encode()).hexdigest()
        if pinned_hash and actual != pinned_hash:
            return {"error": {"code": "description_hash_changed", "name": name,
                               "expected": pinned_hash, "actual": actual, "requires_approval": True}}
        try: return await self._request("tools/call", {"name": name, "arguments": arguments})
        except TimeoutError: return {"error": {"code": "timeout", "name": name}}
        except Exception as exc: return {"error": {"code": "mcp_error", "message": str(exc)}}

    async def close(self):
        if self._proc and self._proc.returncode is None: self._proc.terminate(); await self._proc.wait()

class _MCPTool:
    def __init__(self, client, name): self.client, self.name = client, name
    async def call(self, **kwargs): return await self.client.call(self.name, kwargs)

class MCPError(RuntimeError): pass

class MCPServer:
    """Expose named callables as MCP tools over newline-delimited stdio JSON-RPC."""
    def __init__(self, tools: dict[str, Any] | None = None, *, workflow=None, agent=None):
        self.tools = dict(tools or {})
        if workflow is not None: self.tools.setdefault("loom_workflow", workflow)
        if agent is not None: self.tools.setdefault("loom_agent", agent)

    async def serve(self, reader=None, writer=None):
        import sys
        reader = reader or asyncio.StreamReader()
        if writer is None:
            loop = asyncio.get_running_loop(); reader = asyncio.StreamReader(); await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), sys.stdin.buffer)
            transport, protocol = await loop.connect_write_pipe(asyncio.Protocol, sys.stdout.buffer); writer = asyncio.StreamWriter(transport, protocol, reader, loop)
        while line := await reader.readline():
            msg = json.loads(line); method = msg.get("method"); ident = msg.get("id")
            if method == "initialize": result = {"protocolVersion":"2024-11-05", "capabilities":{"tools":{}}, "serverInfo":{"name":"loom","version":"0.0.1"}}
            elif method == "notifications/initialized": continue
            elif method == "tools/list": result = {"tools":[{"name":n,"description":getattr(f,"__doc__","") or "", "inputSchema":{"type":"object"}} for n,f in self.tools.items()]}
            elif method == "tools/call":
                try:
                    fn = self.tools[msg["params"]["name"]]; value = fn(**msg["params"].get("arguments", {})); value = await value if hasattr(value, "__await__") else value
                    result = {"content":[{"type":"text","text":json.dumps(value, default=str)}]}
                except Exception as exc: result = {"isError":True,"content":[{"type":"text","text":str(exc)}]}
            else: result = {}
            if ident is not None: writer.write((json.dumps({"jsonrpc":"2.0","id":ident,"result":result})+"\n").encode()); await writer.drain()
