---
id: D-0001
title: Retire APM and use a pure Python 3 stdlib sync engine backed by SHA-pinned sources.json
status: accepted
date: 2026-12-23
decision-makers: [owner]
proposed-by: agent
consulted: []
supersedes: []
superseded-by:
revisit-when: an open-source, zero-open-core, dependency-light package manager natively supports Antigravity, Claude Code, Codex, and Hermes with fail-closed 40-char SHA verification and strict foreign-file preservation
---

# Retire APM and use a pure Python 3 stdlib sync engine backed by SHA-pinned `sources.json`

## Context and Problem Statement

`agent-dotfiles` previously split deployment across two mechanisms: `apm`
(`microsoft/apm` with `apm.yml` and `apm.lock.yaml`) for installing skills and
compiling root instruction files, plus `scripts/sync.py` for everything `apm`
did not own (settings merges, MCP projection, Pi support, teardown, and drift
checks).

In practice, carrying `apm` as an external backbone created three recurring
problems:

1. **Extra toolchain dependency** on fresh macOS and headless Linux jumpbox
   machines before bootstrap could even run.
2. **Incomplete harness coverage** for the current multi-harness stack
   (Antigravity, Claude Code, Codex, Hermes, plus optional Copilot and Pi),
   forcing `scripts/sync.py` to own most of the deployment surface anyway.
3. **Weak ownership boundaries** when coexisting with foreign skills and
   hand-authored root files managed by other tools.

PR #364 retired `apm` and consolidated user-scope deployment into a pure Python
3 standard-library sync engine backed by `sources.json`.

## Decision Drivers

- **Zero third-party runtime dependencies:** Bootstrap must work on any macOS
  or Linux host with only `python3` and `git`.
- **Fail-closed supply-chain reproducibility:** Every skill source must pin an
  immutable 40-character git commit SHA, verified after checkout against a
  clean working tree.
- **Strict FOSS & exit path:** No closed or open-core package manager lock-in.
- **Single deployment owner:** One idempotent engine (`scripts/sync.py`) owns
  `apply`, `status`, `doctor`, and `remove` with full `--dry-run` support.

## Considered Options

1. **Retire `apm` and use a pure Python 3 stdlib sync engine with `sources.json`.**
2. **Keep `microsoft/apm` + `scripts/sync.py` hybrid wrapper.**
3. **Vendor all skill content directly inside `agent-dotfiles/skills/`.**

## Decision Outcome

Chosen option: **1** — implemented and merged in PR #364 (`09672c7`).

```mermaid
flowchart LR
  MANIFEST["sources.json<br/>(name · git · 40-char ref · skills_path)"]
  FETCH["scripts/sync_sources.py<br/>git fetch + rev-parse HEAD + status --porcelain"]
  CACHE["~/.agent-dotfiles/sources/<name>"]
  COPY["Atomic stage & swap<br/>(symlink-escape checked)"]
  CANON["~/.agents/skills/<skill>"]

  MANIFEST --> FETCH
  FETCH -->|"verified clean SHA"| CACHE
  CACHE --> COPY
  COPY --> CANON
```

*In words:* `sources.json` declares each git skill repository pinned to a full
40-character commit SHA. `scripts/sync.py apply` fetches each source into
`~/.agent-dotfiles/sources/<name>`, verifies via `git rev-parse HEAD^{commit}`
and `git status --porcelain` that the checkout matches the exact SHA and is
clean, rejects any escaping symlink inside a skill tree, and atomically copies
only rostered skills from `settings/default-skills.txt` into `~/.agents/skills/`.

### Rules

1. `sources.json` MUST be pure JSON parsed with Python's standard library and
   every `ref` MUST be a 40-character lowercase hexadecimal commit SHA (never a
   branch or tag).
2. `scripts/sync.py` and its companion `scripts/sync_*.py` modules MUST NOT
   import third-party runtime packages.
3. `scripts/sync.py` MUST fail closed if a cached checkout is dirty, its `HEAD`
   disagrees with `sources.json`, or a skill tree contains a symlink escaping
   the skill directory.
4. `install.sh` MUST require only `bash`, `python3`, and `git`.

### Consequences

- **Good:** Fresh macOS and Linux hosts bootstrap with zero external package
  managers or pip installs.
- **Good:** One codebase owns fetch, verification, compilation, settings merge,
  MCP projection, status, doctor, and reversible removal.
- **Good:** Full `--dry-run` preview and isolated `HOME=/tmp/...` end-to-end
  testing work offline or online without touching the real `$HOME`.
- **Bad:** `agent-dotfiles` maintains its own git fetch/verify and instruction
  compilation code (`scripts/sync_*.py`), covered by the `tests/test_sync_*.py`
  suite.

### Confirmation

- `scripts/validate_repository.py` (`validate_skill_source_pins`) fails CI if
  `sources.json` is missing, malformed, or uses a non-SHA `ref`.
- `tests/test_sync_native_sources.py`, `tests/test_sync_pinned_sources.py`, and
  `tests/test_sync_subprocess_isolation.py` verify clean-checkout enforcement,
  symlink-escape rejection, and `$HOME` isolation on every PR.

### Exit path

`sources.json` is a 10-line plain JSON manifest of `{name, git, ref, skills_path}`
entries, and `settings/default-skills.txt` is a plain text list of skill names.
Migrating to a future FOSS skill manager requires only translating those two
files into the new tool's manifest and retiring `scripts/sync_sources.py`;
`instructions/`, `hooks/`, `settings/`, and `agents/` require no format changes.

## Pros and Cons of the Options

### 1. Pure Python 3 stdlib sync engine + `sources.json`

- **Good:** Zero third-party dependencies; deterministic SHA verification;
  exact control over foreign-file preservation and profile scoping.
- **Bad:** Small (~1,500 LOC modular) Python stdlib codebase to test and maintain.

### 2. Keep `microsoft/apm` + `scripts/sync.py` hybrid

- **Good:** Reuses an external installer for the subset of harnesses `apm`
  supports.
- **Bad:** Two overlapping sync layers, external runtime install prerequisite,
  and recurring drift between `apm`-managed and `sync.py`-managed surfaces.

### 3. Vendor skills directly in `agent-dotfiles/skills/`

- **Good:** Zero git fetch step during `apply`.
- **Bad:** Breaks separation between portable skill content (`jonhill90/skills`)
  and personal harness configuration (`#9`), preventing independent installation
  of individual skills.

## More Information

- Implemented in PR #364 (`09672c7`).
- Runtime modules: `scripts/sync.py`, `scripts/sync_sources.py`,
  `scripts/sync_root_files.py`, `scripts/sync_skills.py`.
- Manifest reference: [docs/reference/sync-and-profiles.md](../reference/sync-and-profiles.md).
