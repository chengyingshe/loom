# Modules

| Module | Responsibility |
| --- | --- |
| `loom.core.types` / `errors` | Messages, usage, run results, stop reasons, structured errors. |
| `loom.core.events` | Four-level typed event stream (agent/turn/message/tool) with monotonic `seq`. |
| `loom.core.context` | `RunContext`, dependency injection, deterministic clock/ID injection. |
| `loom.core.model` / `scripted` | Narrow Model protocol; `ScriptedModel`/`FakeModel` for zero-key deterministic runs. |
| `loom.core.tools` / `registry` | `@tool` contract and schema derivation; instance registry with catalog whitelist and scope injection. |
| `loom.core.policy` | Allow/Deny/RequireApproval gate; DEFAULT/EXPLORE/DONT_ASK modes; tighten-only composition. |
| `loom.core.budget` | Budget and usage ledger with reserve/settle for parallel sub-budgets. |
| `loom.core.loop` / `agent` | Agent loop state machine; `Agent[Deps, Output]`, `simple_agent`, structured output. |
| `loom.core.journal` / `checkpoint` / `approval` / `replay` | Append-only trajectory, resumable snapshots, deferred approval with signed tokens, replay/fork. |
| `loom.models.openai_compat` | OpenAI-compatible model adapter (optional extra; core stays dependency-light). |
| `loom.workflow` | WorkflowSpec IR, expression language, canonical hash, static validation, deterministic Runner, Builder, code export. |

Planned layers: `loom.harness` (presets + middleware), `loom.extensions` (MCP/Skills), and the Studio visual editor. See the roadmap in the README.
