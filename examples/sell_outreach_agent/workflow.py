"""The eight-stage sell outreach WorkflowSpec and JSON dual entry points."""
from __future__ import annotations

import json
from pathlib import Path

from loom.workflow import Workflow, agent, gate, human, llm
from loom.workflow.canonical import spec_hash as canonical_hash

SPEC_PATH = Path(__file__).with_name("sell_outreach.json")

def build_workflow() -> Workflow:
    return (Workflow("sell_outreach")
        .inputs(query=str)
        .state(leads=list, evidence_ok=bool, saved=list, draft=str, compliant=bool,
               approved=bool, sent=list, followup_round=int)
        .node("discover", agent("discover", preset="research", task="{{state.query}}"))
        .node("evidence", gate(checks=["source_url", "email"], max_retries=1, retry_to="discover"))
        .node("save", ("skill", {"tool": "save_lead", "approval": "never"}))
        .node("draft", llm(model="scripted", prompt="Draft outreach for {{state.leads}}"))
        .node("compliance", gate(checks=["suppression", "unsubscribe", "daily_limit"], max_retries=0))
        .node("confirm", human(prompt="Confirm this exact email", show=["draft", "recipient"]))
        .node("send", ("skill", {"tool": "send_email", "approval": "always"}))
        .node("followup", ("loop", {"body": "reply_thread", "max_rounds": 3, "until": "replied"}))
        .build())

def load_spec():
    from loom.workflow import WorkflowSpec
    return WorkflowSpec.model_validate(json.loads(SPEC_PATH.read_text()))

def spec_hash():
    return canonical_hash(build_workflow().spec)
