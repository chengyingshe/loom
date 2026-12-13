import asyncio

from loom import simple_agent, tool
from loom.core import CoreJournal
from loom.core.model import ModelEvent


def test_resume_token_requires_explicit_shared_secret_and_rejects_expired_or_tampered():
    journal = CoreJournal(secret=b"shared-secret")
    token = journal.issue_token("approval:run:100")
    assert CoreJournal.restore([], secret=b"shared-secret").verify_token(token, now=101, max_age_s=2)
    assert not CoreJournal.restore([], secret=b"other-secret").verify_token(token)
    assert not journal.verify_token(token + "x")
    assert not journal.verify_token(token, now=103, max_age_s=2)


def test_prepare_runs_each_round_and_terminal_call_closes_tools():
    async def run():
        calls = []

        @tool()
        async def echo(value: str):
            return value

        class Model:
            async def complete(self, request):
                calls.append((list(request.messages), list(request.tools)))
                if len(calls) == 1:
                    yield ModelEvent(kind="tool_call", tool_name="echo", tool_args={"value": "x"})
                else:
                    yield ModelEvent(kind="text", text="done")

        prepared = []

        def prepare(messages, schemas, *, terminal):
            prepared.append((terminal, len(schemas), len(messages)))
            return messages + ([{"role": "system", "content": "prepared"}] if not terminal else []), schemas

        result = await simple_agent(model=Model(), tools=[echo], prepare=prepare).run("go")
        assert result.output == "done"
        assert [item[0] for item in prepared] == [False, False, True]
        assert prepared[-1][1] == 0
        assert prepared[-1][1] == 0

    asyncio.run(run())


def test_exclusive_tool_never_overlaps_parallel_tool():
    async def run():
        active = 0
        maximum = 0
        events = []

        async def tracked(name):
            nonlocal active, maximum
            events.append((name, "start"))
            active += 1
            maximum = max(maximum, active)
            await asyncio.sleep(0.01)
            active -= 1
            events.append((name, "end"))
            return name

        @tool(concurrency="parallel")
        async def read_one():
            return await tracked("read")

        @tool(concurrency="exclusive")
        async def exclusive_one():
            return await tracked("exclusive")

        class Model:
            def __init__(self):
                self.turn = 0

            async def complete(self, request):
                self.turn += 1
                if self.turn == 1:
                    yield ModelEvent(kind="tool_call", tool_name="read_one")
                    yield ModelEvent(kind="tool_call", tool_name="exclusive_one")
                else:
                    yield ModelEvent(kind="text", text="done")

        result = await simple_agent(model=Model(), tools=[read_one, exclusive_one]).run("go")
        assert result.stop_reason is None
        assert maximum == 1
        assert events == [("read", "start"), ("read", "end"), ("exclusive", "start"), ("exclusive", "end")]

    asyncio.run(run())
