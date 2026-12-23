"""Tests for scripts/docs_lint.py. Every fixture is a throwaway tempdir
git repo -- this suite never touches this repo's own docs/ tree."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

P = (Path(__file__).parent.parent / "scripts" / "docs_lint.py").resolve()
spec = importlib.util.spec_from_file_location("docs_lint", P)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)

VALID_DECISION = """---
id: D-0001
title: Sample decision
status: accepted
date: 2026-12-23
decision-makers: [owner]
revisit-when: requirements change
---

# Sample decision

## Context and Problem Statement

Context.

## Decision Drivers

- Driver

## Considered Options

1. Option A

## Decision Outcome

Chosen option: 1.

### Exit path

Reversible.

## Pros and Cons of the Options

### 1. Option A

- Good: simple

## More Information

- Ref
"""

VALID_STANDARD = """---
id: STD-0001
title: Sample standard
status: active
scope: repository
check: scripts/docs_lint.py
---

# STD-0001: Sample standard

## Rules

1. Follow the layout.

## Verification

Run `scripts/docs_lint.py`.
"""

VALID_RUNBOOK = """---
title: Verify sample workflow
status: draft
kind: manual
trigger: on request
outcome: clean verification
needs: python3
---

# Verify sample workflow

## Before you start

Check tools.

## Steps

1. Run check.
   why: confirms behavior.
   expect: exit 0.

## If it fails

Stop and inspect logs.

## Afterwards

Record result.

## Related

- STD-0001
"""


def git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)


def git_add(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)


class UnclassifiedRootFiles(unittest.TestCase):
    def test_classified_tree_with_readme_indexes_is_clean(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for sub in ("decisions", "standards", "reference", "runbooks"):
                folder = root / "docs" / sub
                folder.mkdir(parents=True)
                (folder / "README.md").write_text(f"# {sub}\n")
            (root / "docs" / "README.md").write_text("# Docs\n")
            (root / "docs" / "PRD.md").write_text("# PRD\n")
            (root / "docs" / "SPEC.md").write_text("# SPEC\n")
            self.assertEqual(m.check_unclassified_root_files(root), [])

    def test_loose_root_file_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs").mkdir()
            (root / "docs" / "loose.md").write_text("just some prose\n")
            violations = m.check_unclassified_root_files(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("docs/loose.md", violations[0])

    def test_legacy_tombstone_at_root_now_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "reference").mkdir(parents=True)
            (root / "docs" / "reference" / "README.md").write_text("# Ref\n")
            (root / "docs" / "legacy.md").write_text(
                "# legacy\n\n"
                "Status: superseded routing location. Canonical content moved, not copied.\n\n"
                "Continue to [legacy](reference/legacy.md).\n"
            )
            violations = m.check_unclassified_root_files(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("docs/legacy.md", violations[0])

    def test_missing_kind_folder_readme_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "decisions").mkdir(parents=True)
            violations = m.check_unclassified_root_files(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("missing required README.md index", violations[0])

    def test_forbidden_subdirectories_fail(self):
        for bad in ("canonical", "plans", "playbooks", "adr", "scratch", "historical", "corpus", "research"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                (root / "docs" / bad).mkdir(parents=True)
                violations = m.check_unclassified_root_files(root)
                self.assertEqual(len(violations), 1)
                self.assertIn(f"docs/{bad}/", violations[0])


class NoStateFilesInDocs(unittest.TestCase):
    def test_clean_tree_has_no_violations(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "reference").mkdir(parents=True)
            (root / "docs" / "reference" / "a.md").write_text("A\n")
            self.assertEqual(m.check_no_state_files_in_docs(root), [])

    def test_json_anywhere_under_docs_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "reference").mkdir(parents=True)
            (root / "docs" / "reference" / "state.json").write_text("{}")
            violations = m.check_no_state_files_in_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("state.json", violations[0])

    def test_jsonl_fails_too(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs").mkdir()
            (root / "docs" / "log.jsonl").write_text("")
            violations = m.check_no_state_files_in_docs(root)
            self.assertEqual(len(violations), 1)


class ZeroDuplicateChecksums(unittest.TestCase):
    def test_unique_files_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "a.md").write_text("alpha\n")
            (root / "b.md").write_text("beta\n")
            git_add(root)
            self.assertEqual(m.check_zero_duplicate_checksums(root), [])

    def test_byte_identical_tracked_files_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "a.md").write_text("same content\n")
            (root / "b.md").write_text("same content\n")
            git_add(root)
            violations = m.check_zero_duplicate_checksums(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("a.md", violations[0])
            self.assertIn("b.md", violations[0])

    def test_symlink_alias_is_not_a_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "AGENTS.md").write_text("shared content\n")
            (root / "CLAUDE.md").symlink_to("AGENTS.md")
            git_add(root)
            self.assertEqual(m.check_zero_duplicate_checksums(root), [])

    def test_untracked_duplicate_is_not_checked(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "a.md").write_text("same\n")
            git_add(root)
            (root / "b.md").write_text("same\n")
            self.assertEqual(m.check_zero_duplicate_checksums(root), [])


class StructuredDocs(unittest.TestCase):
    def test_valid_decision_standard_and_runbook_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "decisions").mkdir(parents=True)
            (root / "docs" / "standards").mkdir(parents=True)
            (root / "docs" / "runbooks").mkdir(parents=True)
            (root / "docs" / "decisions" / "0001-sample.md").write_text(VALID_DECISION)
            (root / "docs" / "standards" / "0001-sample.md").write_text(VALID_STANDARD)
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(VALID_RUNBOOK)
            self.assertEqual(m.check_structured_docs(root), [])

    def test_decision_missing_exit_path_and_wrong_id_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "decisions").mkdir(parents=True)
            bad = VALID_DECISION.replace("id: D-0001", "id: D-9999").replace(
                "### Exit path", "### Notes"
            )
            (root / "docs" / "decisions" / "0001-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            joined = "\n".join(violations)
            self.assertIn("must match filename", joined)
            self.assertIn("Exit path", joined)

    def test_decision_h2_exit_path_instead_of_h3_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "decisions").mkdir(parents=True)
            bad = VALID_DECISION.replace("### Exit path", "## Exit path")
            (root / "docs" / "decisions" / "0001-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("### Exit path", violations[0])

    def test_decision_fenced_exit_path_heading_does_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "decisions").mkdir(parents=True)
            bad = VALID_DECISION.replace(
                "### Exit path\n\nReversible.",
                "```markdown\n### Exit path\n```",
            )
            (root / "docs" / "decisions" / "0001-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("### Exit path", violations[0])

    def test_standard_missing_verification_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "standards").mkdir(parents=True)
            bad = VALID_STANDARD.replace("## Verification", "## Other")
            (root / "docs" / "standards" / "0001-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("Verification", violations[0])

    def test_runbook_missing_why_line_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            bad = VALID_RUNBOOK.replace("why: confirms behavior.", "notes: none.")
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("step 1", violations[0])
            self.assertIn("why:", violations[0])

    def test_runbook_empty_steps_section_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            bad = VALID_RUNBOOK.replace(
                "1. Run check.\n   why: confirms behavior.\n   expect: exit 0.",
                "",
            )
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("at least one numbered step", violations[0])

    def test_runbook_second_step_missing_expect_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            bad = VALID_RUNBOOK.replace(
                "   expect: exit 0.",
                "   expect: exit 0.\n\n2. Second step.\n   why: does more.",
            )
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("step 2", violations[0])
            self.assertIn("expect:", violations[0])

    def test_runbook_empty_why_value_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            bad = VALID_RUNBOOK.replace("why: confirms behavior.", "why:")
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("why:", violations[0])

    def test_runbook_tilde_fenced_why_does_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            bad = VALID_RUNBOOK.replace(
                "   why: confirms behavior.",
                "   ~~~text\n   ~~~ ~\n   why: fake inside fence\n   ~~~ ~\n   ~~~",
            )
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(bad)
            violations = m.check_structured_docs(root)
            self.assertEqual(len(violations), 1)
            self.assertIn("why:", violations[0])

    def test_runbook_fenced_h2_comment_does_not_truncate_steps(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs" / "runbooks").mkdir(parents=True)
            doc = VALID_RUNBOOK.replace(
                "1. Run check.",
                "1. Run check.\n\n   ```bash\n## shell comment inside fence\n   echo ok\n   ```",
            )
            (root / "docs" / "runbooks" / "verify-sample.md").write_text(doc)
            self.assertEqual(m.check_structured_docs(root), [])


class Run(unittest.TestCase):
    def test_clean_repo_exits_zero(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "docs" / "decisions").mkdir(parents=True)
            (root / "docs" / "decisions" / "README.md").write_text("# Decisions\n")
            (root / "docs" / "decisions" / "0001-sample.md").write_text(VALID_DECISION)
            git_add(root)
            code, lines = m.run(root)
            self.assertEqual(code, 0)
            self.assertTrue(any("all four rules hold" in line for line in lines))

    def test_violations_across_all_four_rules_are_reported_together(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git_repo(root)
            (root / "docs" / "decisions").mkdir(parents=True)
            (root / "docs" / "decisions" / "README.md").write_text("# Decisions\n")
            (root / "docs" / "decisions" / "bad-name.md").write_text("no frontmatter\n")
            (root / "docs" / "loose.md").write_text("dup\n")
            (root / "docs" / "state.json").write_text("{}")
            (root / "other-dup.md").write_text("dup\n")
            git_add(root)
            code, lines = m.run(root)
            self.assertEqual(code, 1)
            joined = "\n".join(lines)
            self.assertIn("unclassified root file", joined)
            self.assertIn("state file under docs/", joined)
            self.assertIn("full-text duplicate", joined)
            self.assertIn("decision filename must match", joined)


if __name__ == "__main__":
    unittest.main()
