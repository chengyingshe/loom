# Sell outreach integration contract

This directory models the LOOM-side contract without touching Sell production.
`FakeSellBackend` is the zero-network test double. `SellBackend` is the real
HTTP adapter; it is opt-in and requires `SELL_API_TOKEN`.

## Stable backend interface

- `search_leads(query)` is read-only (`GET /api/leads?query=...`).
- `save_lead(lead)` is an idempotent write keyed by normalized email
  (`PUT /api/leads/{email}`).
- `draft_outreach(lead, body, subject)` is local and returns the exact payload.
- `check_suppression(email)` includes unsubscribe/bounce state
  (`GET /api/suppression/check?email=...`).
- `send_email(draft, intent, approved)` is external and requires approval
  (`POST /api/outreach/send`). The body includes `intent`; the server must
  treat it as the durable idempotency key and atomically re-check suppression,
  unsubscribe, and daily quota before sending.

The endpoint paths and response fields are intentionally isolated in
`sell_backend.py`. A read-only probe of `https://sell.maxime-she.site` on
2026-12-12 received HTTP 403 for `/`, `/docs`, and `/openapi.json`, so these
paths must be confirmed against the Sell owner's authenticated API contract
before production enablement. No production request was made with a token.

## Security and approval contract

`SELL_API_TOKEN` is injected from the environment and is never logged,
committed, or placed in journal data. Missing credentials fail clearly; the
adapter never silently falls back to the fake backend. The engine re-checks
suppression immediately before every send, requires per-message human
approval, and records approval, intent, and outcome. `intent` makes retries
safe after a crash. The API remains the final authority for suppression,
unsubscribe, bounce, and daily-limit checks.

The eight workflow stages are:
`discover → evidence → save → draft → compliance → confirm → send → followup`.

## Production enablement (requires explicit user confirmation)

1. Obtain the authenticated Sell API contract: base URL, endpoint paths,
   token scope, response schemas, and idempotency semantics. Do not paste the
   token into source, tests, CI logs, or journal output.
2. Create a narrowly scoped token with read leads, write leads/proposals, and
   send-email permissions only if each is separately needed. Export it as
   `SELL_API_TOKEN` in the controlled runtime secret store.
3. Run read-only `search_leads` and suppression checks against a staging or
   allowlisted account. Validate schema mapping and audit fields.
4. Enable writes only for a single approved test lead. Keep send disabled;
   generate drafts and compare the human-approved validated payload.
5. After explicit confirmation of the exact copy and recipient, send one
   message at a time. Reconfirm suppression, unsubscribe, bounce, and daily
   quota immediately before each message. Never batch or auto-confirm.

### Grey rollout and rollback

- Grey rollout: read-only first; then draft-only; then one manually approved
  message; then a small, explicitly approved sequence with a hard daily cap.
- Rollback: disable the adapter/secret and stop the worker; do not retry
  unknown outcomes blindly. Query the `intent` outcome before any recovery.
  Preserve the journal and use the provider's suppression controls for any
  recipient requiring immediate blocking.
- A production switch, token creation, real recipient selection, and every
  real send are outside this change and require the user's confirmation.

## Acceptance checklist

- [ ] Authenticated API paths and scopes confirmed by the Sell owner.
- [ ] Read-only probe and schema mapping pass without production writes.
- [ ] Missing-token and 401/403 behavior is safe and tested.
- [ ] Suppression, unsubscribe, bounce, and daily quota are checked before
      each send and atomically enforced by Sell.
- [ ] Exact approved recipient/subject/body equals the sent payload.
- [ ] Intent/outcome recovery proves zero duplicate sends.
- [ ] Real batch has user-confirmed copy and is sent one message at a time.
- [ ] Rollback owner, secret disable path, and journal retention are known.

Tests use an injected fake HTTP transport only. They are unit tests and do
not represent real Sell API calls.
