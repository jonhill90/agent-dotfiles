---
title: Add or update a SHA-pinned skill source and roster entry
status: draft
kind: manual
trigger: new upstream commit in jonhill90/skills or adding a new FOSS skill repository
runner: operator or agent lane
outcome: sources.json pins an immutable 40-char commit SHA, settings/default-skills.txt reflects any roster or bench changes, and all repo checks pass
needs: git, python3, clean feature branch or isolated git worktree
files: [sources.json, settings/default-skills.txt, scripts/validate_repository.py, docs/reference/provenance-manifest.md]
last-tested:
superseded-by:
---

# Add or update a SHA-pinned skill source and roster entry

## Before you start

Create a feature branch or isolated worktree off `origin/main` (never commit
directly to `main`), and obtain the exact 40-character commit SHA from the
upstream skill repository you are pinning.

## Steps

1. Resolve and verify the exact 40-character upstream commit SHA:

   ```bash
   git ls-remote https://github.com/jonhill90/skills.git HEAD
   ```

   why: `sources.json` forbids branch or tag names so every machine fetches
   byte-identical skill content (`validate_skill_source_pins`).
   expect: a 40-character lowercase hexadecimal SHA followed by `HEAD`.

2. Update `sources.json` with the new 40-character `ref` (or add a new source
   object with `name`, `git`, `ref`, and `skills_path`):

   why: `scripts/sync_sources.py` checks out detached at `ref` and fails closed
   if `HEAD` does not match that exact commit.
   expect: valid JSON in `sources.json` with a 40-char hex `ref`.

3. If adding or benching skills, update `settings/default-skills.txt` (and
   `DEFAULT_SKILLS` in `scripts/validate_repository.py` + `docs/reference/provenance-manifest.md`
   when changing the default package):

   why: every authored skill must be explicitly rostered or listed under
   `[benched]` with an inline `# <reason>` comment, and default-roster skills
   must satisfy SPEC §10.1 rule 5 (`validate_roster_credit`).
   expect: clean diff with no skill listed in both a rostered section and
   `[benched]`.

4. Run the full repository validation, docs lint, and unit test suite:

   ```bash
   python3 -I scripts/validate_repository.py
   python3 -I scripts/docs_lint.py
   python3 -m unittest discover -s tests -v
   ```

   why: catches invalid SHA pins, path-traversal `skills_path`, missing bench
   reasons, broken links, or static-context budget regressions before opening a PR.
   expect: `0 error(s)` from `validate_repository.py`, exit `0` from
   `docs_lint.py`, and `OK` from `unittest`.

## If it fails

- **`ref must be pinned to a 40-character commit SHA`:** Replace any short SHA,
  branch, or tag with the full 40-character commit hash from Step 1.
- **`unexpected/missing default-package skills`:** Reconcile
  `settings/default-skills.txt` with `DEFAULT_SKILLS` in
  `scripts/validate_repository.py` and record the decision in
  `docs/reference/provenance-manifest.md`.
- **`.privacy-denylist not found`:** Create a local gitignored
  `.privacy-denylist` file (never commit it) or verify CI runs with the
  `PRIVACY_DENYLIST` repository secret.

## Afterwards

Verify the pin change in an isolated temporary `$HOME` using
[Verify sync in an isolated HOME](verify-in-isolated-home.md), then open a pull
request with a type-prefixed branch name.

## Related

- [STD-0001: Repository policy, layout, and contribution workflow](../standards/0001-repository-policy-and-layout.md)
- [STD-0002: Free and open-source components, public hygiene, and honest figures](../standards/0002-free-and-open-source-and-public-hygiene.md)
- [Reference: Sync engine, manifests, profiles, and harnesses](../reference/sync-and-profiles.md)
