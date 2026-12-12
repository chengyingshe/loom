import asyncio
from loom import Budget, tool
from loom.core.events import EventStream
from loom.core.registry import ToolRegistry
from loom.core.budget import UsageLedger
from loom.core.errors import BudgetExceeded
from loom.models.scripted import ScriptedModel


def test_event_sequence():
    stream = EventStream(); assert [stream.emit("agent", "start").seq, stream.emit("tool", "done").seq] == [1, 2]

def test_tool_schema_and_registry():
    @tool()
    async def search(query: str) -> list[str]:
        """Search."""
        return []
    assert search.schema["properties"]["query"]["type"] == "string"
    assert ToolRegistry([search]).get("search") is search
    assert asyncio.run(search.call(query="x")) == []

def test_budget_is_structured():
    ledger = UsageLedger(Budget(steps=1)); ledger.reserve_step()
    try: ledger.reserve_step()
    except BudgetExceeded as exc: assert exc.stop_reason.code == "steps_exceeded"
    else: assert False

def test_scripted_model():
    async def run():
        model = ScriptedModel(["hello"]); events = [e async for e in model.complete(__import__("loom.core.model", fromlist=["ModelRequest"]).ModelRequest([]))]
        assert events[0].text == "hello"
    asyncio.run(run())


def test_scripted_model_consumes_queue_and_exhausts():
    async def run():
        from loom.core.model import ModelRequest
        model = ScriptedModel(["one", "two"])
        request = ModelRequest([])
        assert [e.text async for e in model.complete(request)] == ["one"]
        assert [e.text async for e in model.complete(request)] == ["two"]
        assert [e.kind async for e in model.complete(request)] == ["exhausted"]
    asyncio.run(run())


def test_tool_then_text_full_chain():
    async def run():
        from loom import simple_agent
        @tool()
        async def lookup(query: str) -> str: return f"found {query}"
        agent = simple_agent(model=ScriptedModel([
            {"tool_call": {"name": "lookup", "arguments": {"query": "x"}}},
            {"text": "done"},
        ]), tools=[lookup])
        result = await agent.run("find x")
        assert result.output == "done"
    asyncio.run(run())


def test_approval_approve_and_reject_continue_to_text():
    async def run():
        from loom import simple_agent
        from loom.core import DeferredToolRequests
        @tool(side_effect="write", requires_approval=True)
        async def save(value: str) -> str: return f"saved {value}"
        approved = simple_agent(model=ScriptedModel([
            {"tool_call": {"name": "save", "arguments": {"value": "a"}}}, {"text": "approved text"}
        ]), tools=[save])
        pause = await approved.run("save")
        assert isinstance(pause, DeferredToolRequests)
        assert (await approved.resume(pause.pause_token, approve=True)).output == "approved text"
        rejected = simple_agent(model=ScriptedModel([
            {"tool_call": {"name": "save", "arguments": {"value": "b"}}}, {"text": "rejected text"}
        ]), tools=[save])
        pause = await rejected.run("save")
        assert (await rejected.resume(pause.pause_token, approve=False, reason="no")).output == "rejected text"
    asyncio.run(run())


def test_explore_deny_is_structured():
    async def run():
        from loom import PolicyMode, simple_agent
        @tool(side_effect="write")
        async def save(value: str) -> str: return value
        result = await simple_agent(model=ScriptedModel([
            {"tool_call": {"name": "save", "arguments": {"value": "x"}}}
        ]), tools=[save], policy=PolicyMode.EXPLORE).run("save")
        assert result.stop_reason.code == "policy_denied"
        assert "denied" in result.output
    asyncio.run(run())


def test_budget_exceeded_is_structured():
    async def run():
        from loom import simple_agent, Budget
        result = await simple_agent(model=ScriptedModel(["never"]), budget=Budget(steps=0)).run("go")
        assert result.stop_reason.code == "steps_exceeded"
        assert "step budget" in result.output
    asyncio.run(run())


def test_parallel_tool_barrier():
    async def run():
        from loom import simple_agent
        seen = []
        @tool()
        async def first() -> str: seen.append("first"); return "1"
        @tool()
        async def second() -> str: seen.append("second"); return "2"
        result = await simple_agent(model=ScriptedModel([
            {"tool_call": {"name": "first"}}, {"tool_call": {"name": "second"}}, {"text": "done"}
        ]), tools=[first, second]).run("go")
        assert result.output == "done" and set(seen) == {"first", "second"}
    asyncio.run(run())


def test_middleware_order():
    async def run():
        from loom import simple_agent
        from loom.core.middleware import Middleware, MiddlewareStack
        order = []
        class M(Middleware):
            def __init__(self, name): self.name = name
            async def before_run(self, c, p): order.append(self.name + ":before_run")
            async def before_model(self, c, r): order.append(self.name + ":before_model")
            async def after_model(self, c, r): order.append(self.name + ":after_model")
            async def after_run(self, c, r): order.append(self.name + ":after_run")
        from loom.core.loop import AgentLoop
        from loom.core.registry import ToolRegistry
        loop = AgentLoop(ScriptedModel(["ok"]), ToolRegistry([]), middleware=MiddlewareStack([M("a"), M("b")]))
        assert (await loop.run("x")).output == "ok"
        assert order == ["a:before_run", "b:before_run", "a:before_model", "b:before_model", "b:after_model", "a:after_model", "b:after_run", "a:after_run"]
    asyncio.run(run())
