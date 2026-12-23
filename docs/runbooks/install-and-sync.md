---
title: Install and sync agent-dotfiles on macOS or Linux
status: draft
kind: automated
trigger: new machine setup, profile switch, or pulling updates from origin/main
runner: operator
outcome: canonical skills synced to ~/.agents/skills/, profile harness symlinks and compiled instructions in place, global commit-msg hook installed, and sync.py doctor exits 0
needs: bash, python3, git, network access to upstream git skill sources on first fetch
files: [install.sh, scripts/sync.py, sources.json, settings/default-skills.txt]
last-tested:
superseded-by:
---

# Install and sync `agent-dotfiles` on macOS or Linux

## Before you start

Confirm `python3` and `git` are on `PATH`, and confirm you are inside a clean
clone of `jonhill90/agent-dotfiles` on the commit you intend to deploy:

```bash
python3 --version && git --version && git status --short
```

Stop if `git status` shows unintended local edits to `sources.json`,
`instructions/`, or `settings/`.

## Steps

1. Preview every planned change without modifying `$HOME`:

   ```bash
   python3 -I scripts/sync.py apply --profile mac --dry-run
   # On a headless Linux machine, pass: --profile jumpbox
   ```

   why: dry-run prints every fetch, skill copy, symlink, root-file compile, and
   settings merge before a single file in `$HOME` changes, confirming foreign
   skills and hand-authored root files will be `[skip]`ped.
   expect: `[dry-run] apply preview complete (profile: mac|jumpbox, ...)` and
   exit code `0`.

2. Run the idempotent bootstrap for your target profile:

   ```bash
   ./install.sh --profile mac      # macOS desktop
   # OR
   ./install.sh --profile jumpbox  # headless Linux jumpbox
   ```

   why: `install.sh` ensures the shell profile hook block exists, runs
   `scripts/sync.py apply --profile <profile>`, and immediately gates completion
   on `scripts/sync.py doctor`.
   expect: `[ok] apply complete (...)` followed by `Done. Open a NEW terminal ...`
   and exit code `0`.

3. Inspect live deployment status:

   ```bash
   python3 -I scripts/sync.py status --profile mac
   ```

   why: `status` verifies every cached source SHA matches `sources.json`,
   reports zero instruction or roster drift, and lists active MCP projections.
   expect: `0 issue(s)` and exit code `0`.

## If it fails

- **Dirty or mismatched source cache:** `sync.py` fails closed if a cached repo
  under `~/.agent-dotfiles/sources/<name>` has modified or untracked files.
  Remove that single cache directory and re-run `apply`.
- **Missing MCP env var warning in `doctor`:** Set `CONTEXT7_API_KEY` in
  untracked `~/.zshrc.local` if you use Context7; warnings do not abort install.
- **Rollback of `sync.py`-managed surfaces:** Run
  `python3 -I scripts/sync.py remove --dry-run` to inspect reversal, then
  `python3 -I scripts/sync.py remove` to unlink state-tracked skills, symlinks,
  marker-owned root files, MCP blocks, and managed settings snapshots (note:
  managed top-level settings keys restore to their pre-install snapshots;
  `remove` leaves `~/.git-hooks/commit-msg`, global `core.hooksPath`, and the
  `# >>> agent-dotfiles >>>` block in `~/.zshrc` in place — revert those
  manually if you are uninstalling completely).

## Afterwards

Open a new shell (or `source ~/.zshrc`) so `PATH` and `~/.zshrc.local` changes
take effect, then start your coding harness.

## Related

- [D-0001: Retire APM and use SHA-pinned stdlib skill sync](../decisions/0001-retire-apm-and-use-sha-pinned-stdlib-skill-sync.md)
- [D-0002: Canonical `~/.agents/skills/` with profile-scoped symlinks](../decisions/0002-use-canonical-agents-skills-root-with-profile-scoped-symlinks.md)
- [Reference: Sync engine, manifests, profiles, and harnesses](../reference/sync-and-profiles.md)
