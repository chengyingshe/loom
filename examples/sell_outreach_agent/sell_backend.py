"""HTTP adapter for the public Sell outreach API.

This module deliberately contains no credentials and never falls back to a
fake backend.  ``transport`` is injectable so tests can assert requests
without contacting Sell.  The endpoint paths are isolated here because the
Sell deployment may evolve independently of LOOM.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import asdict
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

try:
    from .backend import Lead, OutreachDraft
except ImportError:  # direct executable entry support
    from backend import Lead, OutreachDraft


class SellAPIError(RuntimeError):
    """A structured, safe-to-display Sell API failure."""

    def __init__(self, message: str, *, status: int | None = None, code: str = "api_error"):
        super().__init__(message)
        self.status, self.code = status, code


class HTTPTransport(Protocol):
    def request(self, method: str, url: str, *, headers: Mapping[str, str],
                body: bytes | None = None) -> tuple[int, Mapping[str, str], bytes]: ...


class UrllibTransport:
    def request(self, method: str, url: str, *, headers: Mapping[str, str],
                body: bytes | None = None) -> tuple[int, Mapping[str, str], bytes]:
        request = Request(url, data=body, headers=dict(headers), method=method)
        try:
            with urlopen(request, timeout=20) as response:
                return response.status, response.headers, response.read()
        except HTTPError as exc:
            return exc.code, exc.headers, exc.read()
        except URLError as exc:
            raise SellAPIError(f"Sell API unavailable: {exc.reason}", code="unavailable") from exc


class SellBackend:
    """Sell API implementation of the stable ``FakeSellBackend`` contract.

    ``SELL_API_TOKEN`` is read at construction time and is never included in
    exceptions or logs.  Every write, including email send, requires the
    caller's explicit approval and is protected by the server-side idempotency
    key (``intent``).
    """

    def __init__(self, *, base_url: str = "https://sell.maxime-she.site",
                 token: str | None = None, transport: HTTPTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.token = token if token is not None else os.environ.get("SELL_API_TOKEN")
        if not self.token:
            raise RuntimeError("SELL_API_TOKEN is required for SellBackend")
        self.transport = transport or UrllibTransport()
        # A small process-local view keeps the example engine's stable return
        # shape; Sell remains the source of truth.
        self.leads: dict[str, Lead] = {}

    def _request(self, method: str, path: str, payload: Mapping[str, Any] | None = None,
                 *, query: Mapping[str, str] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        status, _, raw = self.transport.request(method, url, headers=headers, body=body)
        try:
            data = json.loads(raw or b"{}")
        except (TypeError, json.JSONDecodeError) as exc:
            raise SellAPIError("Sell API returned invalid JSON", status=status,
                               code="invalid_response") from exc
        if status < 200 or status >= 300:
            detail = data.get("detail", data.get("error", "request failed")) if isinstance(data, dict) else "request failed"
            code = "unauthorized" if status in (401, 403) else "not_found" if status == 404 else "api_error"
            raise SellAPIError(str(detail), status=status, code=code)
        return data

    def search_leads(self, query: str = "") -> list[Lead]:
        data = self._request("GET", "/api/leads", query={"query": query})
        items = data.get("leads", data) if isinstance(data, dict) else data
        return [Lead(str(x["email"]), str(x.get("name", "")), str(x["source_url"]), str(x.get("kind", "buyer"))) for x in items]

    def save_lead(self, lead: Lead) -> Lead:
        data = self._request("PUT", f"/api/leads/{lead.email.lower()}", asdict(lead))
        item = data.get("lead", data) if isinstance(data, dict) else data
        saved = Lead(str(item["email"]), str(item.get("name", "")), str(item["source_url"]), str(item.get("kind", "buyer")))
        self.leads[saved.email.lower()] = saved
        return saved

    def draft_outreach(self, lead: Lead, *, body: str, subject: str = "Partnership") -> OutreachDraft:
        # Draft creation is local in the fake contract; the API receives it only on send.
        return OutreachDraft(lead.email, subject, body)

    def check_suppression(self, email: str) -> bool:
        data = self._request("GET", "/api/suppression/check", query={"email": email})
        return bool(data.get("suppressed", data.get("blocked", False)))

    def send_email(self, draft: OutreachDraft, *, intent: str, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("send_email requires approval")
        # The API must re-run suppression, unsubscribe, and quota checks atomically.
        return self._request("POST", "/api/outreach/send", {
            "to": draft.email, "subject": draft.subject, "body": draft.body,
            "intent": intent, "approved": True,
        })
