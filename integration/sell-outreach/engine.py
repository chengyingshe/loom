"""Safety-first orchestration model for the six sell acceptance properties."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

try:
    from .backend import FakeSellBackend, Lead, OutreachDraft
except ImportError:  # direct executable example import
    from backend import FakeSellBackend, Lead, OutreachDraft

class ApprovalRequired(RuntimeError): pass
class BudgetExceeded(RuntimeError): pass

@dataclass
class Journal:
    events: list[dict[str, Any]]
    def __init__(self): self.events = []
    def add(self, kind: str, **data):
        self.events.append({"seq": len(self.events), "kind": kind, **data})
    def rebuild(self): return list(self.events)

class OutreachEngine:
    def __init__(self, backend: FakeSellBackend, *, budget: int = 100):
        self.backend, self.budget, self.journal = backend, budget, Journal()
        self.used = 0

    def discover_and_save(self, leads: list[Lead]) -> list[Lead]:
        if len(leads) > self.budget:
            raise BudgetExceeded({"code": "budget_exceeded", "saved": len(self.backend.leads)})
        for lead in leads:
            if not lead.source_url or not lead.email:
                continue
            self.backend.save_lead(lead)
            self.journal.add("lead_saved", email=lead.email, source_url=lead.source_url)
            self.used += 1
        return list(self.backend.leads.values())

    def prepare(self, lead: Lead, body: str) -> OutreachDraft:
        if self.backend.check_suppression(lead.email):
            self.journal.add("suppressed", email=lead.email)
            raise PermissionError("recipient is suppressed")
        draft = self.backend.draft_outreach(lead, body=body)
        self.journal.add("drafted", email=draft.email, body=draft.body)
        return draft

    def send(self, draft: OutreachDraft, *, approved: bool, intent: str, crash: bool = False):
        if not approved:
            self.journal.add("approval_required", email=draft.email)
            raise ApprovalRequired("human confirmation required")
        # Re-check immediately before the external side effect.  The API
        # adapter also performs its atomic server-side compliance checks.
        if self.backend.check_suppression(draft.email):
            self.journal.add("suppressed", email=draft.email)
            raise PermissionError("recipient is suppressed")
        self.journal.add("approved", email=draft.email, body=draft.body)
        if crash:
            self.journal.add("send_intent", intent=intent, email=draft.email)
            raise ConnectionError("simulated crash after intent")
        result = self.backend.send_email(draft, intent=intent, approved=True)
        self.journal.add("send_outcome", **result)
        return result

    def recover_send(self, draft: OutreachDraft, *, intent: str):
        result = self.backend.send_email(draft, intent=intent, approved=True)
        self.journal.add("send_outcome", **result)
        return result
