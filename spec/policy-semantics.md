# LOOM policy semantics (M0)

## Decisions

Every validated action resolves to exactly one of `allow`, `deny`, or
`require_approval`. `deny` is terminal. Approval is not execution: it records
permission for one exact action.

## Monotonic restriction

Policy extensions are deny rules only. A deny rule may turn `allow` or
`require_approval` into `deny`; it cannot grant an action denied elsewhere or
remove an approval requirement. Tool metadata may independently require
approval and therefore tighten a policy `allow`.

## Approval binding

Portable approval identity is `(action name, SHA-256(canonical JSON(args)))`.
Any argument change, including `side_effect`, yields a different identity.
Approval MUST be checked only after argument validation. Tokens additionally
bind the run/pause context and are integrity protected.

The current Python `Policy` uses `(name, repr(sorted(args.items())))` rather
than canonical JSON. This is a recorded implementation mismatch; vectors use
canonical JSON as the cross-language contract and do not silently change the
Python runtime.

## Decision order

1. Validate action shape and tool arguments; invalid actions do not enter policy.
2. Apply deny rules. A match returns `deny`.
3. Apply mode restrictions. In `explore` and `dont_ask`, a tool whose
   `side_effect` is neither absent nor `read` returns `deny`.
4. Match exact approval identity; a match returns `allow`.
5. An unapproved tool with `side_effect=external` returns `require_approval`.
6. Otherwise return `allow`.
7. At orchestration time, tool metadata `requires_approval=true` tightens an
   `allow` to `require_approval`; it never weakens `deny`.
