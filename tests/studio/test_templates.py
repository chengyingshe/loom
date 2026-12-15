"""Backend template validation and runner integration tests.

Each template must pass real validate() and either complete via Runner or
pause at a human / missing-model gate as expected — not just static JSON checks.
"""
import json
from pathlib import Path

import pytest

from loom.workflow import Runner, WorkflowSpec
from loom.workflow.registry import Registry
from loom.workflow.validate import validate

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "studio" / "web" / "src" / "templates"


def _template_registry() -> Registry:
    """Registry pre-loaded with every capability referenced by templates.

    Note: the registry is keyed by name alone, so a name can only appear once.
    ``__deterministic__`` is registered as an agent because that is what
    validate() checks; LLM model names are not validated against the registry.
    """
    reg = Registry()
    noop = lambda state, inputs, node: {}
    for name in ("fetch", "publish"):
        reg.register(name, kind="tool", value=noop)
    for name in ("__deterministic__", "research"):
        reg.register(name, kind="agent", value=noop)
    reg.register("scripted", kind="llm", value=noop)
    return reg


def _load_template(name: str) -> dict:
    path = TEMPLATES_DIR / f"{name}.json"
    assert path.exists(), f"template file missing: {path}"
    return json.loads(path.read_text())


TEMPLATE_IDS = ["research", "approval-loop", "data-pipeline", "loop-retry"]


@pytest.mark.parametrize("name", TEMPLATE_IDS)
def test_template_file_exists(name):
    assert (TEMPLATES_DIR / f"{name}.json").exists()


@pytest.mark.parametrize("name", TEMPLATE_IDS)
def test_template_validates_without_errors(name):
    raw = _load_template(name)
    spec = WorkflowSpec.model_validate(raw)
    result = validate(spec, _template_registry())
    assert result.valid, f"{name} validation errors: {[i.message for i in result.errors]}"


@pytest.mark.parametrize("name", TEMPLATE_IDS)
def test_template_entry_node_exists(name):
    raw = _load_template(name)
    spec = WorkflowSpec.model_validate(raw)
    node_ids = {n.id for n in spec.nodes}
    assert spec.entry in node_ids


@pytest.mark.parametrize("name", TEMPLATE_IDS)
def test_template_name_matches_convention(name):
    raw = _load_template(name)
    spec = WorkflowSpec.model_validate(raw)
    import re
    assert re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", spec.name)


# --- Runner integration: each template must run to completion or pause as expected ---

@pytest.mark.asyncio
async def test_research_template_pauses_at_human():
    """Research workflow should pause at the human approval node."""
    raw = _load_template("research")
    spec = WorkflowSpec.model_validate(raw)
    result = await Runner(spec, registry=_template_registry()).run({"topic": "test"})
    # The research template has a human node; without human_response it pauses
    assert result.status == "paused"
    assert any(e.get("kind") == "human_pending" for e in result.events)


@pytest.mark.asyncio
async def test_approval_loop_template_completes_or_pauses():
    """Approval loop should either complete (if auto-approved) or pause at human."""
    raw = _load_template("approval-loop")
    spec = WorkflowSpec.model_validate(raw)
    result = await Runner(spec, registry=_template_registry()).run({})
    # Accept either completed (no human needed with default inputs) or paused
    assert result.status in ("completed", "paused")


@pytest.mark.asyncio
async def test_data_pipeline_template_completes():
    """Data pipeline is fully deterministic and should complete."""
    raw = _load_template("data-pipeline")
    spec = WorkflowSpec.model_validate(raw)
    result = await Runner(spec, registry=_template_registry()).run({})
    assert result.status == "completed"


@pytest.mark.asyncio
async def test_loop_retry_template_completes_or_stops():
    """Loop-retry uses bounded loop + retry; should complete or stop on budget."""
    raw = _load_template("loop-retry")
    spec = WorkflowSpec.model_validate(raw)
    result = await Runner(spec, registry=_template_registry()).run({})
    assert result.status in ("completed", "stopped")
