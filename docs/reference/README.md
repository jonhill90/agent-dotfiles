# Reference

Living pages explaining how `agent-dotfiles` is structured, configured, and
operated. Steps for running a specific job live in
[`docs/runbooks/`](../runbooks/README.md); foundational architecture choices
and their exit paths live in [`docs/decisions/`](../decisions/README.md).

## Progressive Disclosure: Five Layers

Read from the top down and open only the layer the task requires (aligned with
Central Hub `D-0012` rule 13):

| Layer | What it answers | Where it lives |
|---|---|---|
| 1. Scope & requirements | What the harness is for and its static budgets | [`docs/PRD.md`](../PRD.md) · [`docs/specs/`](../specs/README.md) |
| 2. Standards | Binding repository rules in force now | [`docs/standards/`](../standards/README.md) |
| 3. Architecture & schemas | How sync, profiles, harnesses, memory, and tracking work | This folder (`docs/reference/`) |
| 4. Constraints & rationale | Why foundational choices were made and their exit paths | [`AGENTS.md`](../../AGENTS.md) · [`docs/decisions/`](../decisions/README.md) |
| 5. Operational steps | How to execute one repeatable task safely | [`docs/runbooks/`](../runbooks/README.md) |

## Pages

| Page | Covers |
|---|---|
| [Sync, manifests, profiles, and harnesses](sync-and-profiles.md) | `sources.json` schema, `settings/default-skills.txt` roster format, `mac` vs `jumpbox` profiles, harness targets, CLI commands, and foreign-file preservation |
| [Provenance manifest](provenance-manifest.md) | Adopt / adapt / author / reject decision ledger enforced by `validate_roster_credit` |
| [Agent roster](agent-roster.md) | Reusable agent definitions under `agents/` |
| [Work tracking](work-tracking.md) | GitHub Issues label taxonomy, parked-issue rules, and `gh` workflow |
| [Harness engineering](harness-engineering.md) | Multi-harness surface analysis and projection design background |
| [Loop engineering](loop-engineering.md) | Operating-loop design and verification discipline |
| [Agent engineering lineage](agent-engineering-lineage.md) | Prompt / context / loop / graph vocabulary and primary sources |
| [Memory](memory.md) | Shared durable memory architecture and index caps |
| [Memory done condition](memory-done-condition.md) | Acceptance bar for durable memory behavior |
| [Memory per-agent map contract](memory-per-agent-map-contract.md) | Map-before-search contract for per-agent stores |
| [Map of maps](moc-map-of-maps.md) | Estate-wide pointer list to knowledge and harness stores |
