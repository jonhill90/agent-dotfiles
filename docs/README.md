# Documentation

Documents in `docs/` are sorted by **kind of document**, matching Central Hub's
`D-0012` layout standard so a reader or agent can tell from the folder alone
whether a file is living documentation or a frozen record.

## Map by Kind

| Path | Kind | Holds | Edited? |
|---|---|---|---|
| [`PRD.md`](PRD.md) | Product requirements | Vision, goals, non-goals, and new-machine success criteria | Living |
| [`SPEC.md`](SPEC.md) | Technical specification | System architecture, static-context budgets, and evidence gates | Living |
| [`decisions/`](decisions/README.md) | Decision records (`D-NNNN`) | MADR 4 records explaining *why* foundational choices were made, with exit paths | Frozen (corrected in place with history in git) |
| [`standards/`](standards/README.md) | Standards (`STD-NNNN`) | Binding repository rules in force now, using BCP 14 key words | Living |
| [`reference/`](reference/README.md) | Reference | Exact schemas, profiles, harness targets, provenance ledger, and design docs | Living |
| [`runbooks/`](runbooks/README.md) | Runbooks | Step-by-step operational procedures with `why:` and `expect:` per step | Living |
| [`historical/`](historical/README.md) | Historical archive | Superseded studies, pre-split audits, and point-in-time design notes | Frozen archive |
| [`corpus/`](corpus/index.md) | Corpus snapshots | Point-in-time corpus triage logs and index maps | Frozen archive |
| [`research/`](research/README.md) | Research archive | Multi-model council transcript archives | Frozen archive |

## Layout Rules

1. **No unclassified root files.** Directly under `docs/`, only `README.md`,
   `PRD.md`, and `SPEC.md` are permitted.
2. **Every active kind folder has a `README.md`** indexing its contents.
3. **No forbidden folders.** Do not create `plans/`, `playbooks/`, `how-to/`,
   `tutorials/`, `evidence/`, `adr/`, or `canonical/` under `docs/`.
4. **No state files under `docs/`.** `.json` and `.jsonl` files are forbidden
   anywhere under `docs/`.
5. **No full-text duplicates.** Tracked `.md` and `.py` files must have unique
   content hashes (committed symlinks such as `CLAUDE.md -> AGENTS.md` are
   aliases, not copies).

## Verification

`scripts/docs_lint.py` enforces the directory taxonomy, frontmatter schemas,
required section headings, no-state-file rule, and duplicate-checksum rule on
every pull request:

```bash
python3 -I scripts/docs_lint.py
python3 -I scripts/validate_repository.py
python3 -m unittest discover -s tests -v
```
