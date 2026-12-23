---
description: 'Guidelines for writing, updating, and verifying scripts, hooks, and tests'
applyTo:
  - 'tests/**'
  - '**/*.py'
  - '**/*.sh'
---

# Testing Guidelines

## Verification Stack

Run all repository gates before declaring any change complete:

```bash
python3 -I scripts/validate_repository.py
python3 -I scripts/docs_lint.py
python3 -m unittest discover -s tests -v
```

## Test Engineering Standards

- **Pure stdlib runtime:** `scripts/sync.py` and its modules use Python 3 standard library only (`D-0001`).
- **Isolated fixtures only:** Never mutate the real `$HOME` in unit tests or manual verification; use `tempfile.TemporaryDirectory()` or a throwaway `HOME=/tmp/...` (`docs/runbooks/verify-in-isolated-home.md`).
- **Behavior and failure paths:** Test both allow and block/error directions (especially for `hooks/` guards, parser fail-closed cases, and `sync.py` ownership boundaries).
- **Bidirectional proof:** Confirm new guards or assertions fail against a broken input before accepting green.
- **No silent skips:** Mock external network or subprocess boundaries cleanly so the full `unittest` suite runs offline and deterministically.
