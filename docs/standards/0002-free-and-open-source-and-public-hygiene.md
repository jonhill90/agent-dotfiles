---
id: STD-0002
title: Free and open-source components, public hygiene, and honest figures
status: active
scope: all runtime dependencies, skill sources, documentation, settings fragments, and recorded measurements in jonhill90/agent-dotfiles
why: enforces Central Hub STD-0006 (FOSS + exit paths), D-0013 (public repository hygiene), and the repository's standing Recording Figures discipline
follows: ["OSI Open Source Definition", "FSF Free Software Definition", "Central Hub STD-0006", "Central Hub D-0013"]
check: "scripts/validate_repository.py (validate_privacy, validate_skill_source_pins), tests/test_cross_repo_references.py, and independent PR review"
---

# STD-0002: Free and open-source components, public hygiene, and honest figures

The key words "MUST", "MUST NOT", "SHOULD", and "MAY" in this document are to
be interpreted as described in BCP 14 (RFC 2119, RFC 8174) when, and only when,
they appear in all capitals.

## Rules

### 1. Strict FOSS and exit paths

1. **Zero third-party runtime dependencies in sync.** `scripts/sync.py` and its
   `scripts/sync_*.py` modules MUST run on standard Python 3 stdlib plus `git`
   ([D-0001](../decisions/0001-retire-apm-and-use-sha-pinned-stdlib-skill-sync.md)).
2. **No open-core or source-available lock-in.** Tooling introduced into this
   repository MUST use an OSI-approved or FSF-free licence with no paywalled
   feature tier in the edition run.
3. **Every architecture decision names an exit path.** Every record in
   `docs/decisions/` MUST include an `### Exit path` section stating how to
   leave the chosen mechanism cleanly.
4. **No single-harness lock-in.** Canonical instructions, hooks, and skills
   MUST NOT encode one vendor harness as the only portable source model.

### 2. Public repository hygiene

`jonhill90/agent-dotfiles` is a **public** repository. Every tracked file —
code, docs, settings, hooks, fixtures, and commit messages — MUST obey:

1. **Zero private infrastructure identifiers.** MUST NOT contain private
   hostnames, internal DNS domains, tailnet hostnames, private RFC 1918 or
   CGNAT IP addresses, or machine-specific personal home-directory paths.
2. **Zero secrets or credentials.** MUST NOT commit API keys, tokens, private
   keys, or private MCP endpoints. Environment variables MUST use `${VAR}`
   placeholders in `settings/mcp/servers.json` with real values kept in
   untracked machine-local files (`~/.zshrc.local`).
3. **Zero employer material.** Employer repository content is external research
   input only and MUST NOT be copied, migrated, or adapted into this
   repository.
4. **Privacy denylist enforcement.** `.privacy-denylist` is gitignored (#325)
   and MUST NEVER be committed. Locally, create it at the repo root before
   running `validate_repository.py`; in CI, `.github/workflows/validate.yml`
   materializes it from the `PRIVACY_DENYLIST` repository secret. A missing
   denylist MUST fail closed (exit 2), never skip silently.
5. **No links into private knowledge stores.** Public documentation MUST NOT
   embed private vault paths or link into private notebooks.

### 3. Recording figures honestly

Every number written into `docs/` is either **measured** (a command was run and
its output read) or **inferred** (derived from a setting, prediction, or
arithmetic).

1. **Label every figure and name its instrument.**
   - `scripts/measure_e15.py` reads deployed files under `$HOME` and reports
     declared state.
   - `/context` reports what was actually sent to the model (Claude Code only).
   - `claude plugin details <name>` prices one Claude plugin.
   - `scripts/measure_context.py` queries harnesses live (read its Codex column
     with care: multi-request turns report cumulative billing input across
     requests, so the script blanks multi-request turns rather than printing a
     sum; inspect the first `token_count` event's `last_token_usage` in
     `$CODEX_HOME/sessions` for single-request context size, #44).
2. **Never present predictions or counterfactuals as results.** Record them
   explicitly as notes or estimates, never as measured results.
3. **Never quote an unenumerated count.** Build and verify the list before
   stating how many items it contains.
4. **Correct wrong figures visibly.** When fixing an erroneous figure, state
   what it previously claimed and why it was wrong so the history stays
   auditable.

## Verification

- **Automated:**
  - `python3 -I scripts/validate_repository.py` enforces `validate_privacy`
    (hard-fails if `.privacy-denylist` is absent or any tracked `.md` matches a
    denylisted term) and `validate_skill_source_pins` (40-char immutable SHAs).
  - `python3 -I scripts/docs_lint.py` enforces `### Exit path` in every
    decision record.
  - `python3 -m unittest discover -s tests -v` runs
    `PrivacyDenylistTests`, `PrivacyDenylistWiringTests`, and
    `NoDanglingCrossRepoReferenceTests`.
- **Manual / PR review:** Independent cross-family reviewer audits diffs for
  private hostnames, personal paths, undocumented dependencies, and unlabelled
  figures.
