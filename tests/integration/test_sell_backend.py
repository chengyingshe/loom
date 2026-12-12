import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "integration" / "sell-outreach"))
from backend import Lead, OutreachDraft
from sell_backend import SellAPIError, SellBackend


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, *, headers, body=None):
        self.calls.append((method, url, dict(headers), body))
        return self.responses.pop(0)


def response(payload, status=200):
    return status, {}, json.dumps(payload).encode()


def test_requests_use_bearer_and_expected_shapes():
    t = FakeTransport([
        response({"leads": [{"email": "a@x.test", "name": "A", "source_url": "https://x"}]}),
        response({"suppressed": False}),
        response({"status": "sent", "intent": "i1"}),
    ])
    b = SellBackend(base_url="https://sell.test", token="secret", transport=t)
    assert b.search_leads("buyers")[0].email == "a@x.test"
    assert b.check_suppression("a@x.test") is False
    out = b.send_email(OutreachDraft("a@x.test", "Hi", "Body"), intent="i1", approved=True)
    assert out["status"] == "sent"
    assert all(call[2]["Authorization"] == "Bearer secret" for call in t.calls)
    assert t.calls[0][0:2] == ("GET", "https://sell.test/api/leads?query=buyers")
    payload = json.loads(t.calls[-1][3])
    assert payload == {"to": "a@x.test", "subject": "Hi", "body": "Body", "intent": "i1", "approved": True}


def test_token_is_required_and_never_fake_fallback(monkeypatch):
    monkeypatch.delenv("SELL_API_TOKEN", raising=False)
    try:
        SellBackend(transport=FakeTransport([]))
    except RuntimeError as exc:
        assert str(exc) == "SELL_API_TOKEN is required for SellBackend"
    else:
        assert False


def test_http_errors_are_mapped_without_secret_leak():
    t = FakeTransport([response({"detail": "denied"}, 403)])
    b = SellBackend(token="top-secret", transport=t)
    try:
        b.search_leads()
    except SellAPIError as exc:
        assert exc.code == "unauthorized" and exc.status == 403
        assert "top-secret" not in str(exc)
    else:
        assert False


def test_send_requires_approval_before_transport():
    t = FakeTransport([])
    b = SellBackend(token="secret", transport=t)
    try:
        b.send_email(OutreachDraft("a@x.test", "S", "B"), intent="i", approved=False)
    except PermissionError:
        pass
    else:
        assert False
    assert not t.calls
