# Sell outreach integration contract

This directory models the LOOM-side contract without touching sell production.
`FakeSellBackend` is replaceable by adapters for the lead database, suppression
service, and user-owned mailbox. The tool names and payloads are stable:

- `search_leads(query)` is read-only.
- `save_lead(lead)` is an idempotent write keyed by normalized email.
- `draft_outreach(lead, body, subject)` returns the exact validated payload.
- `check_suppression(email)` must include unsubscribe and bounce signals.
- `send_email(draft, intent, approved)` is external and requires approval. The
  intent/outcome key is durable and prevents a retry from sending twice.

Production replacement must preserve suppression, unsubscribe, daily limits,
per-message human confirmation, and journal evidence. Eight workflow stages are
`discover → evidence → save → draft → compliance → confirm → send → followup`.
The JSON fixture and Builder compile to the same canonical hash.
