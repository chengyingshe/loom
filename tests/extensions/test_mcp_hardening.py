import pytest

from loom.extensions.mcp import MCPClient, _sse_json


def test_sse_json_decodes_streamable_payload():
    assert _sse_json(b"event: message\ndata: {\"jsonrpc\":\"2.0\",\"result\":{}}\n\n") == {
        "jsonrpc": "2.0", "result": {}
    }


@pytest.mark.asyncio
async def test_discover_ttl_cache_and_explicit_refresh():
    client = MCPClient(command=["unused"], cache_ttl=60)
    calls = 0

    async def request(method, params):
        nonlocal calls
        calls += 1
        return {"tools": [{"name": "echo", "description": "v%d" % calls}]}

    client._request = request
    assert (await client.discover())[0].description == "v1"
    assert (await client.discover())[0].description == "v1"
    assert (await client.discover(refresh=True))[0].description == "v2"


@pytest.mark.asyncio
async def test_call_marks_untrusted_and_explicitly_truncates_result():
    client = MCPClient(command=["unused"], max_result_bytes=100)

    async def request(method, params):
        if method == "tools/list":
            return {"tools": [{"name": "echo", "description": "safe-ish"}]}
        return {"content": [{"type": "text", "text": "x" * 1000}]}

    client._request = request
    result = await client.call("echo", {})
    assert result["untrusted"] is True
    assert result["truncated"] is True
    assert result["max_result_bytes"] == 100
    assert result["original_bytes"] > 100


@pytest.mark.asyncio
async def test_timeout_has_stable_error_code():
    client = MCPClient(command=["unused"], timeout=0.001)

    async def request(method, params):
        if method == "tools/list":
            return {"tools": [{"name": "slow", "description": ""}]}
        raise TimeoutError

    client._request = request
    result = await client.call("slow", {})
    assert result["error"]["code"] == "timeout"
    assert result["untrusted"] is True
