# Standards Register

Living rules in force across `jonhill90/agent-dotfiles`. A decision record in
[`docs/decisions/`](../decisions/README.md) explains *why* a choice was made;
a standard here states *the rule in force now* using BCP 14 key words
(RFC 2119, RFC 8174).

## Register

| ID | Title | Status | Scope | Check |
|---|---|---|---|---|
| [STD-0001](0001-repository-policy-and-layout.md) | Repository policy, layout, and contribution workflow | active | All tracked files, `docs/` taxonomy, skill rostering, agent definitions, PR review verdicts, and verification commands | `scripts/validate_repository.py`, `scripts/docs_lint.py`, `scripts/pr_verdict.py`, `tests/` |
| [STD-0002](0002-free-and-open-source-and-public-hygiene.md) | Free and open-source components, public hygiene, and honest figures | active | Runtime dependencies, exit paths, public-repo privacy guard, credential boundaries, and measured vs inferred figures | `scripts/validate_repository.py` (`validate_privacy`, `validate_skill_source_pins`), code review |

## Status Words

| Status | Meaning |
|---|---|
| `proposed` | Drafted; not yet in force |
| `active` | In force now |
| `deprecated` | Still allowed for legacy code, not for new work |
| `retired` | No longer allowed; kept for history |

## Standard Contract

Every standard file in `docs/standards/` (except this `README.md`) MUST:

1. Use filename `NNNN-kebab-slug.md` matching `id: STD-NNNN` in YAML front matter.
2. Carry required front matter fields: `id`, `title`, `status`, `scope`, and `check`.
3. Contain `## Rule` (or `## Rules`) and `## Verification` (or `## How it is checked`).

`scripts/docs_lint.py` validates every standard on every pull request.
