"""Research workflow executable specification.

The same graph is exposed through a Builder and a JSON fixture.  The runner,
checkpoint store, and human response APIs are intentionally explicit so a
future implementation can prove pause/resume and replay semantics.
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

try:
    from examples.model_config import make_model
except ModuleNotFoundError:
    from model_config import make_model
from loom import Budget

try:
    from examples.model_config import print_model_mode
except ModuleNotFoundError:
    from model_config import print_model_mode
from loom.workflow import Workflow, agent, fetch, gate, human, join, llm, parallel, publish, search

SPEC_PATH = Path(__file__).with_name("03_research_workflow.json")

# Deterministic replies for the two llm nodes (plan, write) so the zero-key
# ScriptedModel path reaches the human-approval pause instead of exhausting.
SCRIPTED_EVENTS = [
    "Research plan: search LOOM docs, fetch primary sources, collect evidence with citations.",
    "Draft report: LOOM is a minimal agent runtime with replayable journals, policy gates, and hard budgets.",
]


def build_workflow() -> Workflow:
    return (
        Workflow("research_report")
        .inputs(topic=str)
        .state(plan=dict, findings=list, raw_data=dict, draft=str, approved=bool)
        .budget(Budget(tokens=200_000, wall_s=1_800))
        .node("plan", llm(model="scripted", prompt="Plan research for {{state.topic}}"))
        .node(
            parallel("collect", join="all"),
            branches=[
                agent("search", preset="research", task="{{state.plan}}", tool=search),
                fetch("fetch", source="{{state.topic}}", tool=fetch),
            ],
        )
        .node("join", join("collect"))
        .node("write", llm(model="scripted", prompt="Write from {{state.findings}}"))
        .node("quality", gate(checks=["citations", "evidence"], retry_to="write", max_retries=2))
        .node("human", human(prompt="Approve this report", show=["draft"]))
        .node("publish", publish(approval="always"))
        .build()
    )


def spec_json() -> str:
    return build_workflow().canonical_json()


async def main() -> None:
    workflow = build_workflow()
    print("spec_hash:", workflow.spec_hash)
    print("json_matches_fixture:", json.loads(spec_json()) == json.loads(SPEC_PATH.read_text()))
    model = make_model(SCRIPTED_EVENTS)
    print_model_mode(model)
    result = await workflow.run(
        {"topic": "LOOM agent runtime"}, model=model,
        checkpoint_store=Path(tempfile.mkdtemp(prefix="loom-example-checkpoints-")),
    )
    print(result.status, result.journal_ref)
    if result.stop_reason:
        print("stop_reason:", result.stop_reason)


if __name__ == "__main__":
    asyncio.run(main())
