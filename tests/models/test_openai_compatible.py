import asyncio
import json

from loom import Budget, simple_agent, tool
from loom.models import OpenAICompatibleModel


def test_tool_schema_strips_nonstandard_fields():
    captured = {}

    @tool(side_effect="read")
    async def read_tool(record_id: str) -> str:
        """Read a record."""
        return "42"

    def transport(url, payload, key):
        captured.update(payload)
        return {"choices": [{"message": {"content": "42"}}], "usage": {}}

    model = OpenAICompatibleModel(base_url="https://x/v1", api_key="k", model="m",
                                  transport=transport)
    agent = simple_agent(model=model, tools=[read_tool], budget=Budget(steps=3))
    assert asyncio.run(agent.run("read r-1")).output == "42"
    function = captured["tools"][0]["function"]
    assert set(function) == {"name", "description", "parameters"}
    json.dumps(captured)
