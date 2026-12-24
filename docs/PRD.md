---
type: Document
knowledge_status: canonical
updated: 2026-09-06T23:27:40+00:00
---

# PRD: agent-dotfiles

- **Status:** Approved v1 requirements — 2026-07-13
- **Owner:** Jon Hill
- **Successor to:** `skills` repository identity (rename in place, history preserved)
- **Technical design:** [Phase 1 spec](specs/0001-phase-1-bootstrap-and-layer-architecture.md)

## Problem

Jon's agent workflow — loop discipline, skills, instructions, hooks, MCP
configuration, agents, settings — is scattered across unmanaged surfaces:
project symlinks, frozen `npx skills` copies in `~/.agents/skills`, drifted
plugin versions (superpowers 5.1.0 installed vs 6.1.1 upstream), and setup
knowledge that exists only in memory. Setting up a new machine or a new
harness is a manual, unrepeatable exercise. Behavior differs between
harnesses and models depending on what happens to be installed where.

Four prior generations (vibes v1 infra → PRP framework → symlink projection
layer → portable skills repo) each solved part of this and were outgrown.
The constant across all four was harness engineering and loop engineering;
the missing piece was treating the whole harness as versioned, installable
personal configuration — dotfiles.

## Vision

**Dotfiles for agents.** One versioned repo that makes any machine Jon sits
at, running any supported harness, behave like *his* agent.

Grounding principle (Google "New SDLC" paper, May 2026): **Agent = Model +
Harness**, and the harness dominates observed behavior (~90%). Therefore
the harness — not the model vendor — is where Jon's agent behavior is
defined. The repo is that harness, as code.

**Behavioral parity goal:** the same workflow everywhere. Pi should work
like Claude Code. Sonnet or Kimi under this harness should *run the same
loop* as Fable under Claude Code: orient → plan → implement → verify →
complete, with the same guardrails, memory habits, and communication norms.

**Honest boundary:** harness engineering equalizes *process and guardrails*,
not raw model capability. Weaker models degrade gracefully inside the same
loop — the harness's verification gates carry more weight, not less.

**Token economy:** the agent stays a lightweight generalist that flexes
into specialist roles on demand through progressive disclosure. Static
context (loaded every session) is a hard budget; everything else loads
dynamically via skills and references.

**Self-hosting:** the harness must be sufficient to maintain itself. The
deployed instructions, skills, and sync tooling are the complete toolchain
for changing this repo — an agent running under the managed harness can
implement, validate, deploy, and verify a change to the harness without
unmanaged tools. Behavioral changes still require human-scored evals in a
fresh session (an agent cannot grade the behavior it is currently running);
the self-application guardrail lives in SPEC §7.

## Primary Customer

Jon. Me-first, public-friendly: when personal-workflow needs and public-product needs conflict, personal wins. Public installability of individual skills is a preserved constraint, not the driver.

## Success Criteria

**Primary — the new-machine test:** start with an isolated environment,
run one command sequence, and within 15 minutes the v1 harness behaves like
Jon's agent: managed instructions and skills, durable memory, skill triggering,
and static context within budget. The accepted v1 clean-room platform is Linux;
macOS-only application integration is verified separately and is not implied by
the Linux run.

**Secondary:**

- **Parity:** scenario evals pass on every first-class harness×model pair.
- **Consolidation:** nothing agent-related on Jon's machines is unmanaged —
  no orphaned copies, no drifted versions, no memory-only setup steps.

## Scope

### Managed layers (all five, plus memory tooling)

| Layer | What the dotfiles manage |
|---|---|
| Skills | Portable Agent Skills (own + declared third-party) |
| Instructions | One canonical global AGENTS.md projected per harness |
| Hooks & guardrails | Session bootstraps, validation, safety checks, per-harness shims |
| MCP configuration | Declared servers, env-var auth, projected per harness config format |
| Agents + settings | Subagent definitions, permission allowlists, model defaults |
| Memory (tooling only) | Personal Obsidian vault conventions and validation on every machine; direct file access is the portable backend. Memory *content* is data, not dotfiles — never synced by this repo in v1 |

### First-class harnesses (end state)

Claude Code, Codex, GitHub Copilot, Pi. First-class = tested, configured by
sync, breakage blocks release. Other Agent Skills–compatible harnesses:
best effort via the portable format, no dedicated adapters.

### OS support (end state)

macOS, Windows/WSL, Linux.

### Phasing

The full matrix is 4 harnesses × 3 OSes × 5+ layers. It is delivered as a
vertical slice first; the architecture must not preclude later phases, but
v1 verifies only its own slice.

- **Phase 0 — Distillation research** (complete; decisions live in topical
  docs and detailed prose remains in git history).
- **Phase 1 (v1) — Vertical slice:** Claude Code + Pi configuration and
  behavior. The shared bootstrap core is accepted in an isolated Linux
  environment; macOS-specific integration is verified on Jon's existing Mac.
  Claude Code runs E16 end-to-end. Pi's fresh projection is checked by E16 and
  its behavior is covered by the M5 matrix because third-party provider auth
  is not part of the installer. Complete: E16 attempt 2 passed on isolated
  Linux (2026-07-13, owner-approved deviation); Pi behavior covered by the
  M5 matrix, closed 2026-07-27.
- **Phase 2:** Codex + Copilot first-class; still macOS. Complete:
  first-class flip 2026-07-18 (P2-M3); P2-M4–M7 closed by 2026-07-27
  (SPEC §13).
- **Phase 3:** Windows/WSL and Linux support in the sync tooling.
- **Phase 4:** Curated public bundles/profiles, if demand exists.

## Selection Rubric

No behavioral-layer or tooling winner is chosen by opinion or by what is
currently installed.

**Baseline-first rule (added 2026-07-12):** the starting stack is the
canonical instructions and nothing else. No behavioral component —
skill, hook, or framework — is adopted unless a failing eval justifies
it, and the smallest candidate that fixes the failure wins. Tool skills
use per-skill acceptance checks instead of loop evals; a community
candidate displaces a personal skill only by passing the same checks
with equal or fewer tokens loaded. Process-owning frameworks (spec-kit,
OpenSpec, BMAD, and kin) remain rejected as a family per Non-Goals.

Every candidate is scored against:

1. **Token economy** — respects the static-context budget; specialist
   knowledge behind progressive disclosure. Budget number set in the spec.
2. **Portability** — works on all four first-class harnesses; degrades
   gracefully by model.
3. **Loop coverage** — each loop stage (orient, plan, implement, verify,
   complete) has exactly one owner; no duplicate or ambiguous triggers.
4. **Maintenance ownership** — upstream-maintained > vendored > self-
   authored, at equal quality. No forking/vendoring of maintained projects.
5. **Eval-passing** — the decisive criterion: candidates are kept or cut by
   scenario evals, not by reputation.

## Research Phase (Phase 0) — Completed Deliverables

The dated working notes were temporary scaffolding and are preserved in git
history. Their maintained conclusions live in
[harness-engineering.md](reference/harness-engineering.md) and [memory.md](reference/memory.md).
The eval methodology's conclusions now live in `docs/evals.md` in the
private repository jonhill90/agent-evals, evidence unavailable publicly.

1. **Distillation matrix.** For each source × harness layer × loop stage:
   what it recommends, token cost, portability, conflicts. Sources:
   superpowers 6.x, mattpocock/skills, agent-scripts (steipete),
   microsoft/skills, azure-skills, spec-kit (as counterexample), Anthropic
   docs (Claude Code, Agent Skills spec, engineering posts), OpenAI Codex
   docs, GitHub Copilot docs, Pi docs, Google New-SDLC paper, prior
   RESEARCH.md.
2. **Provenance manifest.** Successor to the initial migration audit (retained in git history): every
   adopt / adapt / author / reject decision recorded with source and
   rationale.
3. **APM verification.** APM is the lead candidate for the sync backbone
   (manifest + lockfile + multi-harness compile + drift detection + content
   security). Must verify before commitment: (a) Pi target support or a
   viable wrapper path; (b) machine/global scope (dotfiles are ~-scoped,
   APM's model is project-scoped). If verified, custom sync code shrinks to
   a thin wrapper; if not, fall back to a custom sync tool (agent-scripts
   pattern) with APM for publishing only.
4. **Memory backend selection.** basic-memory is expected to be replaced.
   Candidates to evaluate: Obsidian CLI, Graphiti, Karpathy-style
   file-based memory, others surfaced by research. Criteria: rubric above
   plus cross-machine story and data ownership.
5. **Eval scenario set.** Per loop stage, behavioral scenarios that define
   "works like Jon's agent" (e.g., interviews before building on vague
   requests; verifies before claiming done). These become the spec's
   acceptance tests for parity.

## Distribution & Boundaries

- **Repo:** renamed to `jonhill90/agent-dotfiles`, evolved in place;
  history and backup branches preserved; GitHub redirects old URLs.
- **Public floor:** individual skills remain installable by strangers via
  `npx skills add` and `apm install`. No APM bundle/profile publishing in
  v1.
- **Privacy:** public repo; secrets externalized (env vars, OS keychain,
  untracked local overrides merged by sync). Validation includes secret
  scanning.
- **Third-party content:** declared, pinned dependencies managed by sync —
  never vendored, never ad-hoc per machine.
- **Employer boundary:** unchanged from AGENTS.md — no employer-owned
  content; employer repos are research evidence only.

## Non-Goals

- Owning the development *process* end-to-end (spec-kit model). Components
  stay small, composable, individually removable.
- Model-capability parity. The harness equalizes workflow, not judgment.
- Syncing memory content, documents, or any user data in v1.
- Supporting every harness on earth. Portable format keeps exits open;
  first-class means four.
- Hand-maintained per-harness projection trees. Projections are generated
  or installer-owned; committed symlink matrices are retired.

## Questions Resolved by the Spec

1. Sync uses pinned APM CLI plus a Python standard-library wrapper.
2. Static context is measured as UTF-8 bytes/4 with an 8,000-token total cap.
3. Evals are manual, evidence-scored fixtures with consecutive-pass guards.
4. Behavioral composition is baseline-first; only failing evals justify a
   component.
5. Memory is a personal Obsidian vault accessed through direct files.
6. Canonical top-level sources feed an installer-owned `.apm/` package view.

## Decision Log

### Intent interview (2026-07-11)

| Decision | Choice |
|---|---|
| Primary customer | Me-first, public-friendly |
| First-class harnesses (end state) | Claude Code, Codex, Copilot, Pi |
| Managed layers | All five + memory tooling |
| OS support (end state) | macOS, Windows/WSL, Linux |
| V1 slice | Claude Code + Pi; Linux clean-room core plus macOS integration |
| Repo identity | Rename in place to `agent-dotfiles` |
| Privacy model | Public repo, secrets externalized |
| Process | Rubric in PRD; research decides; evals arbitrate |
| Success test | New-machine test (primary) |
| APM role | Lead candidate for sync backbone; research verifies Pi + global scope |
| Memory | Tooling in scope, backend researched; content never synced in v1 |

### Spec revision interview (2026-07-12)

| Decision | Choice |
|---|---|
| Superpowers | Dropped entirely (dependency, hook, skills); parts-bin candidate in gap-fill auditions only |
| Behavioral-layer selection | Baseline-first rule (see Selection Rubric); the eval matrix is the distiller, not framework comparison |
| Enforcement hooks | Not researched separately; auditioned only if the baseline shows E14-class failures |
| Tool-skill swaps | Per-skill acceptance checks in `tests/evals/`; community wins on equal coverage + fewer tokens |
| Skill cuts | Propose/veto; cut = delete (git history is the archive). Named: ms-learn, ms-learn-cli, tools/mslearn |
| Obsidian access path | Official Obsidian CLI researched against memory-backend needs before any swap |
| tmux | Community search + acceptance checks before keep/swap decision |
| Machine migration | Superpowers 5.1.0 stays installed until baseline day (its removal is step 1 of the baseline protocol) |

### Repository governance (2026-07-12)

| Decision | Choice |
|---|---|
| Docs vs noise | `docs/` holds living documents only; `tests/evals/` is the permanent test suite; research prose is scaffolding — distilled into topical living docs and deleted at each spec iteration's exit (git/PRs are the archive, manifest cites SHAs) |
| Privacy guard | Employer names and sensitive terms live only in an untracked local `.privacy-denylist`; validation errors on any tracked markdown containing them |
| Privacy guard, CI (2026-08-25, #325) | The denylist's gitignored-ness meant no CI checkout ever had it, so the check silently returned no findings instead of running; a missing denylist is now a hard CI failure (not `[]`), and CI materializes the file from the `PRIVACY_DENYLIST` repository secret so the terms still never enter git |

### Work tracking (2026-07-26)

| Decision | Choice |
|---|---|
| Tracker | GitHub Issues on this repository. `gh` is already the canonical CLI and needs no credential a machine does not already have; conventions in [work-tracking.md](reference/work-tracking.md) |
| Canonical vs tracked | `docs/specs/0001-phase-1-bootstrap-and-layer-architecture.md` §11–§13 and the provenance manifest stay canonical. Issues cite sections rather than restating them; the SPEC wins on disagreement |
| What earns an issue | Open work, and parked decisions whose revisit trigger would otherwise never fire. Not finished work — git and the manifest own history |
| Rubric bypass, recorded | Neither this tracker nor the one it replaced was scored against `tests/evals/acceptance/`, though comparable check files exist for both. This decision is therefore weaker than the rows around it and is the one most open to revisiting on evidence |

**Superseded:** Linear (workspace `jonhill90`, team `AI`), adopted
2026-07-25 and replaced 2026-07-26. Deciding evidence, reproduced after
both configuration defects were fixed: the CLI defaults to
`--state ["unstarted"]` while the team's `ToDo` state is *typed*
`backlog`, so the natural "what is open here?" query returns
`No issues found` at exit 0 while issues are open — indistinguishable
from querying a team that does not exist. Separately, the claude.ai
Linear connector resolves to a different workspace and cannot see the
team at all, which is structural rather than a misconfiguration: one
connector slot, two workspaces. Earlier complaints about a broken
`.linear.toml` are **not** part of the rationale; that was an operator
error, fixed the same day, and the tracker worked afterwards.

### Memory format distillation (2026-07-12)

Design inputs: Karpathy's llm-wiki gist and Google OKF v0.1. INMPARA
and the Second Brain were reviewed for boundary-setting only — owner
decision: they are personal note-taking systems, not harness inputs,
and contribute nothing to the memory schema. The maintained contract is
[memory.md](reference/memory.md). **Corrected 2026-08-23:** this previously cited
detailed analysis as living in git history at `a4de1ac` and `e33f08b`;
neither SHA resolves in this repository's current history (checked against
a full fetch from `origin`, all refs) — the underlying research is not
recoverable from this repo as cited. `memory.md` is the maintained record
of the conclusions.

| Decision | Choice |
|---|---|
| Memory vault format | OKF v0.1-conformant bundle (markdown + frontmatter; `type` required; permissive consumption) — interoperable with any OKF consumer |
| Two systems, hard boundary | Second Brain = Jon's personal notes, kept for himself, not a harness component; Agent Memory vault = agent memory. Never merged; no Second Brain/INMPARA taxonomy (stages, note typologies, MOCs) may enter the memory schema |
| Fact filenames | Semantic kebab slugs (concept = identity; update in place, never duplicate). Timestamp-ID filenames rejected for facts — they are the Second Brain's human-capture pattern |
| Timestamps | ISO 8601 with seconds, UTC, in frontmatter (`created`/`updated`) and log entries — minute precision collides for agent writers; answers YYYYMMDDHHMM-vs-HHMMSS: neither in filenames, seconds in metadata |
| Temporal layer | Append-only `log.md` (OKF/Karpathy format) — cheapest temporal reasoning; shrinks the Graphiti gap |
| Operations model | Karpathy ingest/query/lint; lint stays convention-only until evals show memory rot |

### ACP as a transport adapter, not A2A (2026-08-10)

Design context recovered from the Codex rollout at 2026-08-09T16:33Z and
re-raised by Jon on 2026-08-10 (`jonhill90/agent-dotfiles#23`); the
mechanism-side counterpart of this decision is recorded in `docs/specs/0001-phase-1-bootstrap-and-layer-architecture.md`
§15. **Moved (Phase 1.5 split, #179, 2026-08-12):** the supervisor and lane
code this decision governs moved to `jonhill90/agent-supervisor` (private);
the decision itself is still accurate and stays canonical here, but the
"core" and "lane" it refers to are that repository's code now, not this
one's — see the note on `docs/specs/0001-phase-1-bootstrap-and-layer-architecture.md` §15.

| Decision | Choice |
|---|---|
| Frame | ACP (Agent Client Protocol), not A2A. ACP is LSP-like: a client drives a coding agent over structured messages, the same shape as an editor driving a language server. A2A is agent-to-agent service messaging — a different and heavier problem |
| Why the frame matters | It decides what gets built: under ACP the supervisor is a client and each lane is an agent behind a protocol; under A2A the project would end up standing up services |
| Standing rule | Do not build an A2A service merely to wrap a local CLI. A local process driven over stdio does not need a network service in front of it — if a proposal ends with "and then it listens on a port," re-read this rule |
| Boundary | ACP is a transport adapter behind the portable core, not a replacement for it — the core keeps owning the ledger, ownership-safe transitions, assignment gating, and attention (`docs/specs/0001-phase-1-bootstrap-and-layer-architecture.md` §15) |
