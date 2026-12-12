import asyncio

from loom import ScriptedModel, simple_agent, tool


def test_invalid_tool_arguments_are_model_retryable():
    async def run():
        calls = []

        @tool()
        async def lookup(query: str) -> str:
            calls.append(query)
            return "found"

        agent = simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "lookup", "arguments": {"query": 42}}},
                {"tool_call": {"name": "lookup", "arguments": {"query": "loom"}}},
                {"text": "done"},
            ]),
            tools=[lookup],
        )
        result = await agent.run("search")
        assert result.output == "done"
        assert calls == ["loom"]

    asyncio.run(run())


def test_loop_emits_typed_agent_turn_message_and_tool_events():
    async def run():
        @tool()
        async def echo(value: str) -> str:
            return value

        result = await simple_agent(
            model=ScriptedModel([
                {"tool_call": {"name": "echo", "arguments": {"value": "x"}}},
                {"text": "complete"},
            ]),
            tools=[echo],
        ).run("go")
        levels = [event.level for event in result.events]
        kinds = [event.kind for event in result.events]
        assert levels[0] == "agent"
        assert "started" in kinds
        assert "user" in kinds
        assert "approval_required" not in kinds
        assert "completed" in kinds
        assert kinds[-1] == "text"
        assert [event.seq for event in result.events] == list(range(1, len(result.events) + 1))

    asyncio.run(run())
