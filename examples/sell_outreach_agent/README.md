# Sell outreach agent

This is a governed outreach agent reference application. It keeps discovery,
evidence, saving, drafting, compliance, confirmation, sending, and follow-up
as explicit workflow stages so every external side effect is reviewable.

## Architecture

| Stage | Responsibility |
| --- | --- |
| `discover` | Find candidate leads. |
| `evidence` | Require a source URL and recipient address. |
| `save` | Persist the lead idempotently. |
| `draft` | Produce the exact message body for review. |
| `compliance` | Re-check suppression, unsubscribe state, and daily limit. |
| `confirm` | Require a human to approve the exact recipient and copy. |
| `send` | Perform one approved, intent-idempotent send. |
| `followup` | Keep bounded reply-thread follow-up state. |

`workflow.py` is the code entry point and `sell_outreach.json` is the matching
serialized entry point; both must have the same semantic workflow shape and
hash. `backend.py` is the zero-network fake used by the executable example.
The HTTP adapter in `sell_backend.py` remains opt-in and is covered by injected
transport tests. The original contract and production enablement checklist are
preserved in [`INTEGRATION.md`](INTEGRATION.md).

## Run the zero-key example

From the repository root:

```bash
uv run python -m examples.sell_outreach_agent
uv run python examples/07_sell_outreach.py
```

Both commands use `FakeSellBackend` by default and should exit with status 0.
Their output includes a matching workflow hash, `json_hash_matches: True`, one
sent fake message, and the journal event count. The first send attempt is
intentionally rejected until explicit approval, then the same message is sent
once.

## Compliance boundaries

- Do not touch Sell production or server 2, and do not send real email from
  this example. The default fake backend performs no network I/O.
- `SellBackend` is opt-in and requires `SELL_API_TOKEN`; missing credentials
  fail clearly and never fall back to the fake backend. Tokens never enter
  source, tests, journals, or logs.
- Real sending requires human confirmation for each exact recipient and body.
  Re-check suppression, unsubscribe state, and daily quota immediately before
  every message; do not batch or auto-confirm.
- Production enablement still requires the explicit confirmation checklist in
  [`INTEGRATION.md`](INTEGRATION.md).
