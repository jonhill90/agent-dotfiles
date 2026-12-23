---
title: Verify sync.py in an isolated temporary HOME
status: draft
kind: manual
trigger: before merging changes to sync scripts, profiles, instructions, hooks, or docs layout
runner: operator or agent lane
outcome: dry-run (and optional apply) succeeds for both mac and jumpbox profiles inside a throwaway HOME directory with zero mutations to the real $HOME
needs: python3, git
files: [scripts/sync.py, scripts/sync_core.py, install.sh]
last-tested:
superseded-by:
---

# Verify `sync.py` in an isolated temporary `HOME`

## Before you start

Confirm the scratch path you pick does not exist and is outside your real
`$HOME` (for example `/tmp/test-agent-dotfiles`):

```bash
rm -rf /tmp/test-agent-dotfiles && mkdir -p /tmp/test-agent-dotfiles
```

## Steps

1. Run a dry-run preview for the `mac` profile against the isolated `HOME`:

   ```bash
   HOME=/tmp/test-agent-dotfiles python3 -I scripts/sync.py apply --dry-run --profile mac
   ```

   why: verifies `sources.json` parsing, roster loading, instruction
   compilation, and desktop plugin merging without writing any file to disk.
   expect: `[dry-run] apply preview complete (profile: mac, ...)` and exit code `0`.

2. Run a dry-run preview for the `jumpbox` profile against the same isolated `HOME`:

   ```bash
   HOME=/tmp/test-agent-dotfiles python3 -I scripts/sync.py apply --dry-run --profile jumpbox
   ```

   why: confirms headless profile resolution (`jumpbox`) succeeds cleanly and
   produces a valid preview with zero errors.
   expect: `[dry-run] apply preview complete (profile: jumpbox, ...)` and exit
   code `0`.

3. Verify the scratch directory remained untouched during dry-run and remove it:

   ```bash
   find /tmp/test-agent-dotfiles -mindepth 1
   rm -rf /tmp/test-agent-dotfiles
   ```

   why: proves `--dry-run` is strictly side-effect free and leaves no scratch
   residue behind.
   expect: `find` prints zero lines and `rm -rf` exits `0`.

## If it fails

- **`missing sources.json`:** Run the command from the repository root so
  `scripts/sync.py` resolves `repo_root` correctly.
- **Unexpected files written during `--dry-run`:** Treat as a regression in
  `scripts/sync_*.py`; do not merge until a failing unit test reproduces and
  fixes the leak.

## Afterwards

Record the observed exit codes and profile outputs in your PR verification
summary. Never run `install.sh` without `--dry-run` against a real `$HOME`
during automated verification.

## Related

- [Install and sync agent-dotfiles](install-and-sync.md)
- [STD-0001: Repository policy, layout, and contribution workflow](../standards/0001-repository-policy-and-layout.md)
- [Reference: Sync engine, manifests, profiles, and harnesses](../reference/sync-and-profiles.md)
