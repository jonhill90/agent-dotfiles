# Decision Register

Each foundational architecture choice in `jonhill90/agent-dotfiles` is recorded
as one Markdown file in this folder (`NNNN-slug.md`) using the MADR 4 format
aligned with Central Hub (`D-0001`, `D-0006`, `D-0008`).

**IDs.** `D-NNNN` here is this repository's own sequence starting at `D-0001`.
When citing a decision across repositories, qualify it with the repository name
(for example, `agent-dotfiles D-0001` or `central-hub D-0012`).

## When a Change Warrants an ADR

Write a new decision record when a change:

- introduces, replaces, or retires a runtime dependency, sync mechanism, or
  manifest format;
- changes user-scope `$HOME` layout, ownership boundaries, or preservation
  guarantees across harnesses;
- establishes or alters a security, privacy, or cross-harness compatibility
  boundary that is costly to reverse.

Routine skill roster edits, pin bumps, bug fixes, and documentation refreshes
do **not** require a new ADR — update `docs/reference/` or `docs/runbooks/`
directly.

## Register

| ID | Title | Status | Date |
|---|---|---|---|
| [D-0001](0001-retire-apm-and-use-sha-pinned-stdlib-skill-sync.md) | Retire APM and use a pure Python 3 stdlib sync engine backed by SHA-pinned `sources.json` | accepted | 2026-12-23 |
| [D-0002](0002-use-canonical-agents-skills-root-with-profile-scoped-symlinks.md) | Use canonical `~/.agents/skills/` with profile-scoped harness symlinks and strict ownership preservation | accepted | 2026-12-23 |

## Record Contract

Every file in `docs/decisions/` (except this `README.md`) MUST:

1. Use filename `NNNN-kebab-slug.md` matching `id: D-NNNN` in YAML front matter.
2. Carry required front matter fields: `id`, `title`, `status`
   (`proposed | accepted | rejected | superseded | deprecated`), `date`
   (`YYYY-MM-DD`), `decision-makers`, and `revisit-when`.
3. Include these MADR 4 sections in order:
   - `## Context and Problem Statement`
   - `## Decision Drivers`
   - `## Considered Options`
   - `## Decision Outcome` (containing `### Rules`, `### Consequences`,
     `### Confirmation`, and `### Exit path`)
   - `## Pros and Cons of the Options`
   - `## More Information`
4. Name a concrete **Exit path** (no lock-in; aligned with `STD-0002`).

Records are never deleted; superseded records stay in place with
`status: superseded` and `superseded-by: D-NNNN`. `scripts/docs_lint.py`
validates front matter and required headings on every PR.
