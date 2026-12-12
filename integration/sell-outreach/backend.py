"""Fake backend implementing the stable sell-side tool contract."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Lead:
    email: str
    name: str
    source_url: str
    kind: str = "buyer"

@dataclass(frozen=True)
class OutreachDraft:
    email: str
    subject: str
    body: str

class FakeSellBackend:
    """In-memory substitute for lead DB, suppression list, and email provider."""
    def __init__(self, *, suppressed: set[str] | None = None):
        self.leads: dict[str, Lead] = {}
        self.suppressed = {x.lower() for x in (suppressed or set())}
        self.sent: list[dict[str, Any]] = []
        self._intents: dict[str, dict[str, Any]] = {}

    def search_leads(self, query: str = "") -> list[Lead]:
        return list(self.leads.values())

    def save_lead(self, lead: Lead) -> Lead:
        self.leads.setdefault(lead.email.lower(), lead)
        return self.leads[lead.email.lower()]

    def draft_outreach(self, lead: Lead, *, body: str, subject: str = "Partnership") -> OutreachDraft:
        return OutreachDraft(lead.email, subject, body)

    def check_suppression(self, email: str) -> bool:
        return email.lower() in self.suppressed

    def send_email(self, draft: OutreachDraft, *, intent: str, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("send_email requires approval")
        if intent in self._intents:
            return self._intents[intent]
        outcome = {"intent": intent, "email": draft.email, "subject": draft.subject,
                   "body": draft.body, "status": "sent"}
        self._intents[intent] = outcome
        self.sent.append(outcome)
        return outcome
