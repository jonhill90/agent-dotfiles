# Runbooks

Step-by-step operational procedures for `jonhill90/agent-dotfiles`, following
Central Hub's `D-0012` runbook shape. Each runbook covers one repeatable job,
explains *why* each step runs, states what to *expect*, and documents how to
recover if a step fails.

## Index

| Runbook | Kind | Status | Purpose |
|---|---|---|---|
| [Install and sync agent-dotfiles](install-and-sync.md) | automated | draft | Bootstrap or update a macOS desktop (`mac`) or Linux jumpbox (`jumpbox`) with dry-run preview and `doctor` verification |
| [Add or update a skill source](add-or-update-skill-source.md) | manual | draft | Pin a new 40-char commit SHA in `sources.json`, update `settings/default-skills.txt`, and pass all validation gates |
| [Verify sync in an isolated HOME](verify-in-isolated-home.md) | manual | draft | Test `sync.py` dry-run and apply behavior in a throwaway `HOME=/tmp/...` directory without touching the real `$HOME` |

## Runbook Contract

Every runbook in `docs/runbooks/` (except this `README.md`) MUST:

1. Use kebab-case filename `<verb>-<object>.md`.
2. Carry YAML front matter with required fields: `title`, `status`
   (`draft | tested | superseded | retired`), `kind` (`manual | automated`),
   `trigger`, `outcome`, and `needs`.
3. Include sections: `## Before you start`, `## Steps` (with `why:` and
   `expect:` on each step), `## If it fails`, `## Afterwards`, and
   `## Related`.

`scripts/docs_lint.py` validates every runbook on every pull request.
