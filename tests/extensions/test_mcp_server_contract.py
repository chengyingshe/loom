"""Contract tests for the MCP server JSON-RPC boundary.

These tests intentionally exercise the wire contract through in-memory stdio
streams so they do not need a subprocess or a real MCP client.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from loom.core.policy import Policy
from loom.extensions import MCPServer


class _Writer:
    def __init__(self) -> None:
        self.lines: list[dict[str, Any]] = []

    def write(self, data: bytes) -> None:
        self.lines.append(json.loads(data.decode()))

    async def drain(self) -> None:
        return None


async def _rpc(*messages: object, tools: dict[str, Any] | None = None, **server_kwargs: Any) -> list[dict[str, Any]]:
    reader = asyncio.StreamReader()
    for message in messages:
        if isinstance(message, str):
            line = message
        else:
            line = json.dumps(message)
        reader.feed_data((line + "\n").encode())
    reader.feed_eof()
    writer = _Writer()
    await MCPServer(tools, **server_kwargs).serve(reader, writer)
    return writer.lines


@pytest.mark.asyncio
async def test_tools_list_exposes_callable_input_schema() -> None:
    def add(a: int, b: int = 0) -> dict[str, int]:
        """Add two integers."""
        return {"sum": a + b}

    replies = await _rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        tools={"add": add},
    )

    tool = replies[0]["result"]["tools"][0]
    assert tool["name"] == "add"
    assert tool["description"] == "Add two integers."
    assert tool["inputSchema"]["type"] == "object"
    assert tool["inputSchema"]["properties"]["a"]["type"] == "integer"
    assert tool["inputSchema"]["properties"]["b"]["type"] == "integer"
    assert tool["inputSchema"]["required"] == ["a"]


@pytest.mark.asyncio
async def test_agent_and_workflow_are_advertised_as_tools() -> None:
    async def agent(prompt: str) -> str:
        return prompt

    def workflow(value: str) -> str:
        return value

    replies = await _rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        agent=agent,
        workflow=workflow,
    )

    names = {item["name"] for item in replies[0]["result"]["tools"]}
    assert {"loom_agent", "loom_workflow"} <= names


@pytest.mark.asyncio
async def test_call_validates_missing_and_unknown_arguments() -> None:
    def greet(name: str) -> str:
        return f"hello {name}"

    replies = await _rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params":{"name": "greet", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params":{"name": "greet", "arguments": {"name": "Ada", "extra": 1}}},
        tools={"greet": greet},
    )

    assert replies[0]["id"] == 1
    assert replies[0]["error"]["code"] == -32602
    assert replies[1]["id"] == 2
    assert replies[1]["error"]["code"] == -32602


@pytest.mark.asyncio
async def test_external_tool_requires_policy_approval_then_runs_when_approved() -> None:
    def publish(value: str, side_effect: str = "external") -> str:
        return value

    policy = Policy()
    denied = await _rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params":{"name": "publish", "arguments": {"value": "x"}}},
        tools={"publish": publish},
        policy=policy,
    )
    assert denied[0]["result"]["isError"] is True
    assert "approval" in denied[0]["result"]["content"][0]["text"].lower()

    from loom.core.types import Action
    policy.approve(Action(kind="tool", name="publish", args={"value": "x", "side_effect": "external"}))
    allowed = await _rpc(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params":{"name": "publish", "arguments": {"value": "x"}}},
        tools={"publish": publish},
        policy=policy,
    )
    assert allowed[0]["result"]["isError"] is not True
    assert '"x"' in allowed[0]["result"]["content"][0]["text"]


@pytest.mark.asyncio
async def test_malformed_json_and_unknown_method_return_jsonrpc_errors() -> None:
    replies = await _rpc(
        '{"jsonrpc":"2.0",',
        {"jsonrpc": "2.0", "id": 2, "method": "does/not/exist", "params": {}},
    )

    assert replies[0]["id"] is None
    assert replies[0]["error"]["code"] == -32700
    assert replies[1]["id"] == 2
    assert replies[1]["error"]["code"] == -32601


@pytest.mark.asyncio
async def test_invalid_request_is_rejected() -> None:
    replies = await _rpc({"jsonrpc": "1.0", "id": 1, "method": "tools/list", "params": {}})
    assert replies[0]["id"] is None
    assert replies[0]["error"]["code"] == -32600
