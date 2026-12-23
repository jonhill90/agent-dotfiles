---
description: 'Guidelines for writing and editing documentation under docs/'
applyTo: 'docs/**/*.md'
---

# Documentation Rules

Documentation under `docs/` follows the kind-based `D-0012` layout enforced by
`scripts/docs_lint.py` and `STD-0001`:

## Placement by Kind

- Directly under `docs/`: only `README.md`, `PRD.md`, and `SPEC.md`.
- `docs/decisions/NNNN-<slug>.md`: MADR 4 decision records (`D-NNNN`), including `### Exit path`.
- `docs/standards/NNNN-<slug>.md`: Living rules in force (`STD-NNNN`) using BCP 14 key words with `## Rules` and `## Verification`.
- `docs/reference/`: Living schemas, harness/profile contracts, and design references.
- `docs/runbooks/<verb>-<object>.md`: Operational procedures with `why:` and `expect:` on every numbered step.
- Do not place `.json` or `.jsonl` state files under `docs/`.

## Style & Hygiene

- Lead with tables or diagrams where structured facts are clearer than prose.
- Verify relative links and bare `#N` references (`tests/test_cross_repo_references.py`).
- Label figures as measured (naming the command/instrument) or inferred (`STD-0002`).
- Never commit private hostnames, private IPs, personal home-directory paths, secrets, or employer material (`STD-0002`).
