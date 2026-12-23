# AGENTS.md — agent-dotfiles

Repository rules, routing, and verification gates for agents working in
`jonhill90/agent-dotfiles`. `CLAUDE.md` and `.github/copilot-instructions.md`
are committed symlinks to this file — edit here only.

## Where to Look

Read only the layer needed for the task:

| Need | Canonical Entry | Edited? |
|---|---|---|
| Full documentation map | [docs/README.md](docs/README.md) | Living |
| Repository policy, layout, PR & verification rules | [STD-0001: Repository policy and layout](docs/standards/0001-repository-policy-and-layout.md) | Living |
| FOSS-only, exit paths, public hygiene & recording figures | [STD-0002: FOSS and public hygiene](docs/standards/0002-free-and-open-source-and-public-hygiene.md) | Living |
| Architecture decisions (MADR 4) | [docs/decisions/README.md](docs/decisions/README.md) | Frozen records |
| Sync engine, `sources.json`, profiles & harnesses | [docs/reference/sync-and-profiles.md](docs/reference/sync-and-profiles.md) | Living |
| Product requirements & technical spec | [docs/PRD.md](docs/PRD.md) · [docs/SPEC.md](docs/SPEC.md) | Living |
| Provenance ledger, memory & work tracking | [docs/reference/README.md](docs/reference/README.md) | Living |
| Step-by-step operational guides | [docs/runbooks/README.md](docs/runbooks/README.md) | Living |
| Hook guards & settings fragments | [hooks/README.md](hooks/README.md) · [settings/README.md](settings/README.md) | Living |

## Required Verification

Run before declaring any repository change complete:

```bash
python3 -I scripts/validate_repository.py
python3 -I scripts/docs_lint.py
python3 -m unittest discover -s tests -v
```

- `validate_repository.py` requires `.privacy-denylist` (gitignored locally;
  materialized in CI from the `PRIVACY_DENYLIST` secret). Never commit it.
- If a tracked `.md` file cites a newly opened issue or PR by bare `#N`,
  refresh `tests/fixtures/known_references.txt` in the same change:
  `python3 scripts/refresh_known_references.py`.
- Test sync behavior only against an isolated temporary `$HOME` — see
  [Verify in isolated HOME](docs/runbooks/verify-in-isolated-home.md).

## Hard Guardrails

- **Branch & PR discipline:** Work in a separate branch or worktree with a type
  prefix (`docs/`, `feat/`, `fix/`, `chore/`, `refactor/`). Never commit
  directly to `main`. Before merging a PR you did not author, verify
  `python3 scripts/pr_verdict.py --repo jonhill90/agent-dotfiles --number <N>`
  exits `0` (see [STD-0001](docs/standards/0001-repository-policy-and-layout.md)).
- **Public repository hygiene:** Never commit private hostnames, private IP
  addresses, personal filesystem paths, credentials, tokens, or employer
  material (see [STD-0002](docs/standards/0002-free-and-open-source-and-public-hygiene.md)).
- **Pure Python 3 stdlib runtime:** Do not add third-party runtime dependencies
  to `scripts/sync.py` or reintroduce `apm` (see [D-0001](docs/decisions/0001-retire-apm-and-use-sha-pinned-stdlib-skill-sync.md)).
- **No vendored `skills/` tree:** Skill content is authored in
  `jonhill90/skills` and pinned by 40-character commit SHA in `sources.json`;
  this repo rosters skill names in `settings/default-skills.txt`.
- **Read-only credential store:** Never write to the macOS Keychain — read-only
  lookups only (`security find-generic-password`, `security show-keychain-info`).
- **Honest figures:** Never present an inferred number as measured; state the
  instrument beside every figure (see [STD-0002](docs/standards/0002-free-and-open-source-and-public-hygiene.md)).
- **Scope boundary:** Documentation or knowledge edits do not authorize changes
  to hooks, overlays, settings, scripts, or sync behavior unless scoped by the task.
