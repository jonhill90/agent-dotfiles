---
id: STD-0001
title: Repository policy, layout, and contribution workflow
status: active
scope: all tracked files, docs/ taxonomy, skill rostering, agent definitions, hooks, PR review verdicts, and required verification in jonhill90/agent-dotfiles
why: aligns agent-dotfiles with Central Hub's D-0012 kind-based docs layout while consolidating every standing repository policy invariant from docs/canonical/repository-policy.md
follows: ["RFC 2119", "RFC 8174", "Central Hub D-0012"]
check: "scripts/validate_repository.py, scripts/docs_lint.py, scripts/pr_verdict.py, and python3 -m unittest discover -s tests"
---

# STD-0001: Repository policy, layout, and contribution workflow

The key words "MUST", "MUST NOT", "SHOULD", and "MAY" in this document are to
be interpreted as described in BCP 14 (RFC 2119, RFC 8174) when, and only when,
they appear in all capitals.

## Rules

### 1. Product boundaries

1. **No vendored `skills/` directory.** Skill implementations live in
   `jonhill90/skills` (public) or private skill repositories, never in this
   repository (#9). This repository declares immutable 40-character commit SHA
   pins in `sources.json` and rosters skill names in
   `settings/default-skills.txt`.
2. **Ownership-scoped native sync.** `scripts/sync.py` MUST manage only skills
   in `settings/default-skills.txt` and root files carrying `SYNC_MARKER`.
   Unmanaged directories, foreign or user-retargeted symlinks, and hand-authored
   root files MUST be preserved untouched; foreign settings keys and hooks MUST
   be preserved during `apply` (on `remove`, unmanaged top-level keys remain
   untouched while managed top-level keys restore to their pre-install
   snapshots; [D-0002](../decisions/0002-use-canonical-agents-skills-root-with-profile-scoped-symlinks.md)).
3. **Canonical content stays out of harness-owned directories.** `.claude/` and
   `.github/` hold repo-development configuration and CI automation only.
   Retired committed symlink projections (`.agents/skills`, `.claude/skills`,
   `.codex/skills`, `.claude/agents`, `.codex/agents`, `.github/agents`) MUST
   NOT reappear (`validate_projections`).
4. **Independent skill installability.** Installing one skill upstream MUST NOT
   force adoption of the full personal workflow.
5. **No project-specific or employer-specific material.** Keep project-specific
   deployment policy in its own project and keep employer-specific material out
   of this repository.
6. **Eval repository boundary.** Behavioral scenarios, counter-scenarios,
   harness runners, results and transcripts, scoring and arming tools, and eval
   methodology belong to the private `jonhill90/agent-evals` repository (#10).
   This repository retains only the narrow release/compatibility checks it needs
   for its own deployed static-context budget: `scripts/measure_e15.py`,
   `scripts/measure_context.py`, and their tests.
7. **Provenance ledger stays canonical here.**
   `docs/reference/provenance-manifest.md` remains in this repository because
   `validate_roster_credit` in `scripts/validate_repository.py` is its live
   consumer enforcing SPEC §10.1 rule 5 (#18).
8. **Supervisor boundary.** Tmux-lane supervisor code (`scripts/supervisor/`)
   moved to `jonhill90/agent-supervisor` in Phase 1.5 (#179) and MUST NOT be
   re-added here.

### 2. Canonical repository layout

```text
README.md                 # lean overview + Mermaid diagram + quickstart
AGENTS.md                 # authoritative agent rules (CLAUDE.md and .github/copilot-instructions.md symlink here)
sources.json              # 40-char SHA-pinned git skill sources (stdlib JSON)
install.sh                # idempotent macOS/Linux bootstrap
instructions/
  global.instructions.md  # canonical global instructions (within static-context cap)
  overlays/               # per-harness additions compiled natively
agents/                   # reusable agent definitions (kebab-case .md)
hooks/                    # canonical guard scripts + git commit-msg hook
settings/                 # sync-managed merge patches + default-skills.txt roster
scripts/                  # pure-stdlib sync engine, validators, and linters
tests/                    # offline unittest suite
docs/
  README.md               # canonical map of docs by kind
  PRD.md                  # living product requirements
  SPEC.md                 # living technical specification
  decisions/              # frozen MADR 4 records (D-NNNN)
  standards/              # living rules in force now (STD-NNNN)
  reference/              # living system, schema, profile, and design reference
  runbooks/               # living step-by-step operational procedures
  historical/             # frozen historical studies and pre-split notes
  corpus/                 # frozen corpus triage snapshots
  research/               # frozen council transcript archives
```

- Directly under `docs/`, ONLY `README.md`, `PRD.md`, and `SPEC.md` are
  permitted.
- `docs/` MUST NOT contain `plans/`, `playbooks/`, `how-to/`, `tutorials/`,
  `evidence/`, `adr/`, or `canonical/` subdirectories.
- `docs/` MUST NOT contain `.json` or `.jsonl` state files.
- Every `.github/instructions/*.instructions.md` glob MUST match at least one
  tracked file (`tests/test_instruction_globs.py`, #28).

### 3. Skill authoring, rostering, and agent authoring

1. **Author skill content upstream** in `jonhill90/skills` following that
   repository's contract — never inside `agent-dotfiles`.
2. **Roster an existing skill here** by:
   1. Adding its name to `settings/default-skills.txt` (or `[benched]` with an
      explicit reason; every unrostered skill is accounted for, #181).
   2. Bumping the source `ref` in `sources.json` to the new immutable 40-char
      commit SHA.
   3. Running the full verification gate below.
3. **Harness-specific extensions** MUST carry an explicit compatibility note
   and MUST NOT replace the portable workflow.
4. **Agent definitions** live in `agents/<kebab-case>.md`, keep harness-specific
   projections or schemas in adapter directories, and validate tool lists as YAML
   arrays where required.
5. **Development workflow:**
   1. Orient in the repository and inspect current changes.
   2. Define observable success criteria.
   3. Use red-green-refactor for behavioral code.
   4. Make the smallest coherent change.
   5. Run repository validation, relevant script tests, and language-specific
      tests when changing bundled scripts or tools.
   6. Review the diff for generated files, broken links, and source duplication.

### 4. Branching, work tracking, and PR review discipline

1. **GitHub Issues** on `jonhill90/agent-dotfiles` are the tracking surface
   for open work (`gh issue list`; conventions in
   [docs/reference/work-tracking.md](../reference/work-tracking.md)). Parked
   decisions get a `Parked: <subject>` issue naming the revisit trigger;
   finished work does not get backfilled into issues.
2. **Branching:** Use a separate branch or worktree with a type prefix
   (`docs/`, `feat/`, `fix/`, `chore/`, `refactor/`). Never commit directly to
   `main`. Close tracked issues with `Fixes #N` in the PR body.
3. **Merging PRs you did not author:** When multiple agent lanes share one
   GitHub login, `gh pr review --approve` is refused as self-review. Record
   cross-lane review via a plain PR comment carrying:

   ```text
   Verdict: APPROVE            (or REQUEST CHANGES, with specifics)
   Review-Lane: <reviewing lane's own name>
   Reviewed-SHA: <the exact head commit SHA reviewed>
   ```

   with `Author-Lane: <authoring lane's own name>` in the PR body, and run:

   ```bash
   python3 scripts/pr_verdict.py --repo jonhill90/agent-dotfiles --number <N>
   ```

   Merge ONLY on exit code `0` (`approved`). Every non-zero exit (`1` rejected,
   `2` no verdict, `3` same lane / stale SHA / missing trailer) blocks merge.
   This check is run directly at merge time and is intentionally not wired into
   `.github/workflows/validate.yml` (which validates PR content and never merges).

### 5. Operational guardrails

1. **tmux is not a database.** Apply the authorship test: values *our system*
   wrote are records and belong in a ledger, not in tmux window names; values
   tmux or the kernel produced (`#{window_activity}`, `#{pane_in_mode}`,
   `#{pane_pid}`, `ps`) are measurements and may be read freely. Destructive
   tmux commands in `scripts/` or `tests/` MUST isolate with `unset TMUX` /
   `env -u TMUX`, `TMUX_TMPDIR`, and `assert_isolated_tmux` (#260).
2. **Read-only credential store (no exceptions).** The macOS Keychain MUST
   NEVER be written to — including to repair, reset, or probe an item
   (`agent-estate#665`). Read-only lookups (`security find-generic-password`,
   `security show-keychain-info`) only; enforced by
   `hooks/keychain-write-guard.sh`.
3. **Distribution.** Use `npx skills` for project-local single-skill installs
   and `scripts/sync.py apply` for user-scope multi-harness deployment. MUST NOT
   hand-maintain a growing matrix of harness skill copies. Generated outputs
   MUST identify their canonical source via `SYNC_MARKER`.
4. **Authoring and hygiene guardrails.**
   - **Do:** use current primary documentation for changing formats and tools;
     install skills selectively; preserve progressive disclosure; keep generic
     improvements upstream here; document compatibility assumptions.
   - **Do not:** add duplicate skill identities; load every skill into every
     workflow by default; encode one harness as the portable source model; or
     claim validation without running the required verification commands.

## Verification

Run all three checks before declaring any change complete:

```bash
python3 -I scripts/validate_repository.py
python3 -I scripts/docs_lint.py
python3 -m unittest discover -s tests -v
```

- When citing a new issue or PR in this repository by bare `#N` in a tracked
  `.md` file, refresh the offline manifest in the same change:

  ```bash
  python3 scripts/refresh_known_references.py
  ```

  Do NOT add stale-manifest numbers to
  `tests/fixtures/reference_guard_allowlist.json` (#34); that allowlist is
  reserved for genuinely unresolvable historical references.
- `validate_repository.py` checks retired projections, skill roster, bench
  reasons, provenance credit (`docs/reference/provenance-manifest.md`),
  `sources.json` 40-char SHA pins, privacy denylist, destructive tmux verb
  isolation, and static-context token caps.
- `docs_lint.py` checks the `docs/` kind taxonomy, required folder READMEs,
  structured front matter and headings for decisions/standards/runbooks, zero
  state files under `docs/`, and zero full-text duplicates.
