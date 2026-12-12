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
