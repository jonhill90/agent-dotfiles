#!/usr/bin/env python3
"""Enforce the kind-based docs/ layout and structured document contracts
(aligned with Central Hub D-0012, MADR 4 decisions, STD-NNNN standards, and
runbook structure). Four hard-fail rules, pure Python 3 stdlib:

  1. Kind-based docs/ layout: directly under docs/, only living entry points
     on ROOT_ALLOWLIST (README.md, PRD.md, SPEC.md) are allowed, and every
     subdirectory must be in CLASSIFIED_SUBDIRS (decisions, standards,
     reference, runbooks, historical, corpus, research). Active kind folders
     (decisions, standards, reference, runbooks) must contain a README.md
     index. Forbidden folders (canonical, plans, playbooks, how-to,
     tutorials, evidence, adr) and unclassified loose files fail loudly.
  2. No state files (.json / .jsonl) anywhere under docs/, recursively.
  3. Zero full-text duplicates by sha256 across all tracked .md and .py
     files in the repository (symlinks such as CLAUDE.md -> AGENTS.md are
     aliases, not copies).
  4. Structured document contracts:
     - docs/decisions/NNNN-<slug>.md: MADR 4 front matter + required sections
       including an Exit path.
     - docs/standards/NNNN-<slug>.md: STD-NNNN front matter + Rule(s) and
       Verification sections.
     - docs/runbooks/<verb>-<object>.md: runbook front matter + required
       sections including why: and expect: lines under ## Steps.

Every check function takes `repo` as an explicit parameter so unit tests in
tests/test_docs_lint.py run against isolated throwaway fixtures.

Run: python3 -I scripts/docs_lint.py
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

ROOT_ALLOWLIST = {
    "README.md": "canonical map of all documentation by kind",
    "PRD.md": "living product requirements document",
    "SPEC.md": "living technical specification",
}

CLASSIFIED_SUBDIRS = {
    "decisions",
    "standards",
    "reference",
    "runbooks",
    "historical",
    "corpus",
    "research",
}

REQUIRED_INDEX_SUBDIRS = {
    "decisions",
    "standards",
    "reference",
    "runbooks",
}

NUMBERED_DOC_RE = re.compile(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
RUNBOOK_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DECISION_REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "date",
    "decision-makers",
    "revisit-when",
)
DECISION_STATUSES = {"proposed", "accepted", "rejected", "superseded", "deprecated"}
DECISION_REQUIRED_HEADINGS = (
    "## Context and Problem Statement",
    "## Decision Drivers",
    "## Considered Options",
    "## Decision Outcome",
    "## Pros and Cons of the Options",
    "## More Information",
)

STANDARD_REQUIRED_FIELDS = ("id", "title", "status", "scope", "check")
STANDARD_STATUSES = {"proposed", "active", "deprecated", "retired"}

RUNBOOK_REQUIRED_FIELDS = ("title", "status", "kind", "trigger", "outcome", "needs")
RUNBOOK_STATUSES = {"draft", "tested", "superseded", "retired"}
RUNBOOK_KINDS = {"manual", "automated"}
RUNBOOK_REQUIRED_HEADINGS = (
    "## Before you start",
    "## Steps",
    "## If it fails",
    "## Afterwards",
    "## Related",
)


def _parse_frontmatter(path: Path) -> tuple[dict[str, str] | None, str, str | None]:
    """Parse flat YAML front matter using stdlib only.

    Returns (mapping, body, error). Keys with blank values stay present with
    empty string values so callers can tell missing keys from empty ones.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeError) as exc:
        return None, "", f"unreadable UTF-8: {exc}"

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, "missing opening YAML front matter delimiter '---'"

    closing = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            closing = idx
            break
    if closing is None:
        return None, text, "unclosed YAML front matter block"

    data: dict[str, str] = {}
    for raw in lines[1:closing]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if raw.startswith((" ", "\t")):
            continue
        if ":" not in raw:
            continue
        key, _, value = raw.partition(":")
        val = value.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        data[key.strip()] = val

    body = "\n".join(lines[closing + 1 :])
    return data, body, None


FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})")


def _strip_fenced_blocks(text: str) -> str:
    """Remove Markdown fenced code blocks (both backtick and tilde fences)
    line-by-line so fenced comments or examples never spoof headings or steps."""
    out: list[str] = []
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        if not fence_char:
            m = FENCE_OPEN_RE.match(line)
            if m:
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                continue
            out.append(line)
        else:
            stripped = line.lstrip(" \t")
            if stripped.startswith(fence_char * fence_len) and not stripped.strip(fence_char + " \t"):
                fence_char = ""
                fence_len = 0
    return "\n".join(out)


def _heading_set(body: str) -> set[str]:
    cleaned = _strip_fenced_blocks(body)
    return {
        line.strip()
        for line in cleaned.splitlines()
        if line.startswith(("## ", "### "))
    }


def _section_text(body: str, heading: str) -> str:
    cleaned = _strip_fenced_blocks(body)
    lines = cleaned.splitlines()
    capturing = False
    collected: list[str] = []
    for line in lines:
        if line.strip() == heading:
            capturing = True
            continue
        if capturing and line.startswith("## "):
            break
        if capturing:
            collected.append(line)
    return "\n".join(collected)


def check_unclassified_root_files(repo: Path) -> list[str]:
    """Rule 1: kind-based docs/ layout and required folder README indexes."""
    docs = repo / "docs"
    violations: list[str] = []
    if not docs.is_dir():
        return violations

    for entry in sorted(docs.iterdir()):
        if entry.is_dir():
            if entry.name not in CLASSIFIED_SUBDIRS:
                violations.append(
                    f"docs/{entry.name}/: unrecognized top-level directory "
                    f"(expected one of {sorted(CLASSIFIED_SUBDIRS)})"
                )
            elif entry.name in REQUIRED_INDEX_SUBDIRS and not (entry / "README.md").is_file():
                violations.append(
                    f"docs/{entry.name}/: missing required README.md index"
                )
            continue

        if entry.name in ROOT_ALLOWLIST:
            continue

        violations.append(
            f"docs/{entry.name}: unclassified root file -- only "
            f"{sorted(ROOT_ALLOWLIST)} are allowed directly under docs/; "
            f"place documents in {sorted(CLASSIFIED_SUBDIRS)}"
        )

    return violations


def check_no_state_files_in_docs(repo: Path) -> list[str]:
    """Rule 2: no .json/.jsonl anywhere under docs/, recursively."""
    docs = repo / "docs"
    violations: list[str] = []
    if not docs.is_dir():
        return violations
    for p in sorted(docs.rglob("*")):
        if p.suffix in (".json", ".jsonl"):
            violations.append(
                f"{p.relative_to(repo)}: state file under docs/ -- "
                "documentation and generated/derived state are different "
                "trees, this does not belong here"
            )
    return violations


def check_zero_duplicate_checksums(repo: Path) -> list[str]:
    """Rule 3: no two tracked .md/.py files share a sha256 of their full
    byte content. Scope is the whole repo, not just docs/."""
    out = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "*.md", "*.py"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    by_hash: dict[str, list[str]] = {}
    for rel in out.splitlines():
        if not rel.strip():
            continue
        path = repo / rel
        if path.is_symlink() or not path.is_file():
            # Symlinks (e.g. CLAUDE.md -> AGENTS.md) are aliases, not copies.
            continue
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        by_hash.setdefault(h, []).append(rel)
    violations: list[str] = []
    for h, paths in sorted(by_hash.items()):
        if len(paths) > 1:
            violations.append(
                f"full-text duplicate (sha256 {h[:12]}): {', '.join(sorted(paths))}"
            )
    return violations


def _check_decision_file(path: Path, repo: Path) -> list[str]:
    rel = path.relative_to(repo)
    violations: list[str] = []
    match = NUMBERED_DOC_RE.fullmatch(path.name)
    if not match:
        violations.append(
            f"{rel}: decision filename must match NNNN-kebab-slug.md"
        )
    expected_id = f"D-{match.group(1)}" if match else None

    fm, body, err = _parse_frontmatter(path)
    if err or fm is None:
        return violations + [f"{rel}: {err}"]

    for field in DECISION_REQUIRED_FIELDS:
        if not fm.get(field, "").strip():
            violations.append(f"{rel}: missing required front matter field '{field}'")

    if expected_id and fm.get("id") != expected_id:
        violations.append(
            f"{rel}: front matter id {fm.get('id')!r} must match filename ({expected_id!r})"
        )
    status = fm.get("status", "")
    if status and status not in DECISION_STATUSES:
        violations.append(
            f"{rel}: invalid decision status {status!r} "
            f"(expected one of {sorted(DECISION_STATUSES)})"
        )
    date_val = fm.get("date", "")
    if date_val and not DATE_RE.fullmatch(date_val):
        violations.append(f"{rel}: date {date_val!r} must match YYYY-MM-DD")

    headings = _heading_set(body)
    for heading in DECISION_REQUIRED_HEADINGS:
        if heading not in headings:
            violations.append(f"{rel}: missing required section '{heading}'")
    if "### Exit path" not in headings:
        violations.append(f"{rel}: missing required section '### Exit path'")

    return violations


def _check_standard_file(path: Path, repo: Path) -> list[str]:
    rel = path.relative_to(repo)
    violations: list[str] = []
    match = NUMBERED_DOC_RE.fullmatch(path.name)
    if not match:
        violations.append(
            f"{rel}: standard filename must match NNNN-kebab-slug.md"
        )
    expected_id = f"STD-{match.group(1)}" if match else None

    fm, body, err = _parse_frontmatter(path)
    if err or fm is None:
        return violations + [f"{rel}: {err}"]

    for field in STANDARD_REQUIRED_FIELDS:
        if not fm.get(field, "").strip():
            violations.append(f"{rel}: missing required front matter field '{field}'")

    if expected_id and fm.get("id") != expected_id:
        violations.append(
            f"{rel}: front matter id {fm.get('id')!r} must match filename ({expected_id!r})"
        )
    status = fm.get("status", "")
    if status and status not in STANDARD_STATUSES:
        violations.append(
            f"{rel}: invalid standard status {status!r} "
            f"(expected one of {sorted(STANDARD_STATUSES)})"
        )

    headings = _heading_set(body)
    if "## Rule" not in headings and "## Rules" not in headings:
        violations.append(f"{rel}: missing required section '## Rule' or '## Rules'")
    if "## Verification" not in headings and "## How it is checked" not in headings:
        violations.append(
            f"{rel}: missing required section '## Verification' or '## How it is checked'"
        )

    return violations


def _check_runbook_file(path: Path, repo: Path) -> list[str]:
    rel = path.relative_to(repo)
    violations: list[str] = []
    if not RUNBOOK_NAME_RE.fullmatch(path.name):
        violations.append(
            f"{rel}: runbook filename must be lowercase kebab-case .md"
        )

    fm, body, err = _parse_frontmatter(path)
    if err or fm is None:
        return violations + [f"{rel}: {err}"]

    for field in RUNBOOK_REQUIRED_FIELDS:
        if not fm.get(field, "").strip():
            violations.append(f"{rel}: missing required front matter field '{field}'")

    status = fm.get("status", "")
    if status and status not in RUNBOOK_STATUSES:
        violations.append(
            f"{rel}: invalid runbook status {status!r} "
            f"(expected one of {sorted(RUNBOOK_STATUSES)})"
        )
    kind = fm.get("kind", "")
    if kind and kind not in RUNBOOK_KINDS:
        violations.append(
            f"{rel}: invalid runbook kind {kind!r} "
            f"(expected one of {sorted(RUNBOOK_KINDS)})"
        )

    headings = _heading_set(body)
    for heading in RUNBOOK_REQUIRED_HEADINGS:
        if heading not in headings:
            violations.append(f"{rel}: missing required section '{heading}'")

    steps_body = _section_text(body, "## Steps")
    if "## Steps" in headings:
        numbered_steps = re.split(r"(?m)^(\d+)\.\s+", steps_body)
        # re.split with a capturing group yields [preamble, num1, text1, num2, text2, ...]
        step_pairs = [
            (numbered_steps[i], numbered_steps[i + 1])
            for i in range(1, len(numbered_steps) - 1, 2)
        ]
        if not step_pairs:
            violations.append(
                f"{rel}: '## Steps' must contain at least one numbered step"
            )
        else:
            for step_num, step_text in step_pairs:
                if not re.search(r"(?m)^[ \t]*why:[ \t]*\S", step_text):
                    violations.append(
                        f"{rel}: step {step_num} in '## Steps' is missing a 'why:' line"
                    )
                if not re.search(r"(?m)^[ \t]*expect:[ \t]*\S", step_text):
                    violations.append(
                        f"{rel}: step {step_num} in '## Steps' is missing an 'expect:' line"
                    )

    return violations


def check_structured_docs(repo: Path) -> list[str]:
    """Rule 4: enforce MADR 4 decisions, STD-NNNN standards, and D-0012 runbooks."""
    docs = repo / "docs"
    violations: list[str] = []
    if not docs.is_dir():
        return violations

    checks = (
        ("decisions", _check_decision_file),
        ("standards", _check_standard_file),
        ("runbooks", _check_runbook_file),
    )
    for subdir, fn in checks:
        folder = docs / subdir
        if not folder.is_dir():
            continue
        for entry in sorted(folder.glob("*.md")):
            if entry.name == "README.md":
                continue
            violations.extend(fn(entry, repo))

    return violations


def run(repo: Path) -> tuple[int, list[str]]:
    checks = [
        ("kind-based docs/ layout and folder indexes", check_unclassified_root_files),
        ("no state files under docs/", check_no_state_files_in_docs),
        ("zero full-text duplicates by checksum", check_zero_duplicate_checksums),
        ("structured decisions, standards, and runbooks", check_structured_docs),
    ]
    lines: list[str] = []
    total = 0
    for label, fn in checks:
        violations = fn(repo)
        if violations:
            lines.append(f"FAIL -- {label} ({len(violations)}):")
            for v in violations:
                lines.append(f"  - {v}")
        else:
            lines.append(f"ok   -- {label}")
        total += len(violations)
    lines.append("")
    if total:
        lines.append(
            f"docs-lint: {total} violation(s). Fix them; this script does not repair anything."
        )
        return 1, lines
    lines.append("docs-lint: all four rules hold.")
    return 0, lines


def main() -> int:
    code, lines = run(REPO)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
