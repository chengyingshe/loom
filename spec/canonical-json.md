# LOOM canonical JSON profile (M0)

Canonical JSON is UTF-8 JSON used before hashing approval payloads and portable
artifacts.

1. Objects are serialized with keys in ascending Unicode code-point order.
2. Arrays retain their declared order. Object order is never semantically
   significant.
3. No insignificant whitespace is emitted (`separators=(",", ":")`).
4. Strings are emitted as UTF-8 (`ensure_ascii=false`). Unicode is preserved as
   supplied; implementations MUST NOT add NFC/NFD normalization.
5. JSON booleans and null use `true`, `false`, and `null`.
6. Integers use base-10 with no leading zero (except `0`). Negative zero is
   canonicalized to `0`.
7. Finite non-integral numbers use the host's shortest round-trippable decimal
   representation. NaN and infinities are forbidden. Producers SHOULD avoid
   floating-point values in signed security payloads when interoperability
   cannot be demonstrated by a conformance vector.
8. The digest is lowercase `sha256(canonical_bytes).hexdigest()`.

Workflow-spec hashing additionally follows the Python implementation: migrate to
`spec_version=1`, omit top-level `layout`, sort edges by source-node order with
retry edges first, and omit model defaults when hashing a validated
`WorkflowSpec`.
