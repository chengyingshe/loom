import asyncio
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from loom.extensions import ExtensionRegistry, MCPClient, SkillLoader, TrustLevel


class _MCPHandler(BaseHTTPRequestHandler):
    calls: ClassVar[list[str]] = []

    def do_POST(self):
        size = int(self.headers["Content-Length"])
        request = json.loads(self.rfile.read(size))
        self.__class__.calls.append(request["method"])
        method = request["method"]
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05"}
        elif method == "notifications/initialized":
            result = {}
        elif method == "tools/list":
            result = {"tools": [{"name": "add", "description": "local",
                                  "inputSchema": {"type": "object", "properties": {
                                      "a": {"type": "integer"}, "b": {"type": "integer"}},
                                      "required": ["a", "b"]}}]}
        else:
            result = {"content": [{"type": "text", "text": "ok"}]}
        body = ("data: " + json.dumps({"jsonrpc": "2.0", "id": request.get("id"), "result": result}) + "\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


@pytest.mark.asyncio
async def test_http_transport_real_roundtrip():
    _MCPHandler.calls = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MCPHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = await MCPClient(f"http://127.0.0.1:{server.server_port}").connect()
        tools = await client.discover()
        result = await client.call("add", {"a": 2, "b": 3})
        assert tools[0].schema["required"] == ["a", "b"]
        assert result["untrusted"] is True
        assert _MCPHandler.calls[:3] == ["initialize", "notifications/initialized", "tools/list"]
        await client.close()
    finally:
        server.shutdown()
        thread.join(timeout=2)


@pytest.mark.asyncio
async def test_catalog_trust_is_checked_when_loading_skill(tmp_path: Path):
    path = tmp_path / "SKILL.md"
    path.write_text("---\nname: listed\ndescription: catalog skill\n---\nbody\n")
    registry = ExtensionRegistry(catalog={"listed": {"permissions": [], "scope": []}})
    skill = SkillLoader(registry=registry, trust=TrustLevel.CATALOG).load(path)
    assert skill.trust == TrustLevel.CATALOG
    with pytest.raises(PermissionError):
        SkillLoader(registry=ExtensionRegistry(), trust=TrustLevel.CATALOG).load(path)


@pytest.mark.asyncio
async def test_server_approval_is_bound_to_exact_arguments():
    from loom.core.policy import Policy
    from loom.core.types import Action
    from loom.extensions.mcp import MCPServer

    policy = Policy()
    policy.approve(Action(kind="tool", name="publish", args={"value": "approved", "side_effect": "external"}))
    server = MCPServer({"publish": lambda value, side_effect="external": value}, policy=policy)
    reader = asyncio.StreamReader()
    reader.feed_data((json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "publish", "arguments": {"value": "changed"}}}) + "\n").encode())
    reader.feed_eof()

    class Writer:
        def __init__(self): self.lines = []
        def write(self, data): self.lines.append(json.loads(data))
        async def drain(self): pass

    writer = Writer()
    await server.serve(reader, writer)
    assert writer.lines[0]["result"]["isError"] is True


@pytest.mark.asyncio
async def test_stdio_reconnect_reinitializes_before_discover(tmp_path: Path):
    marker = tmp_path / "first"
    script = tmp_path / "server.py"
    script.write_text(
        "import json, os, sys\n"
        f"marker = {str(marker)!r}\n"
        "for line in sys.stdin:\n"
        " m=json.loads(line); method=m.get('method')\n"
        " if method == 'initialize': result={}\n"
        " elif method == 'notifications/initialized': result={}\n"
        " elif method == 'tools/list' and not os.path.exists(marker): open(marker,'w').close(); sys.exit(0)\n"
        " elif method == 'tools/list': result={'tools':[{'name':'ok','description':'reconnected'}]}\n"
        " else: result={}\n"
        " if 'id' in m: print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':result}), flush=True)\n"
    )
    client = await MCPClient([sys.executable, str(script)], reconnects=1).connect()
    try:
        tools = await client.discover()
        assert tools[0].name == "ok"
    finally:
        await client.close()
