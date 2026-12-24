"""Guard against path-scoped instruction files that match zero tracked files.

`.github/instructions/*.instructions.md` files use `applyTo` globs evaluated by
VS Code and GitHub Copilot. A file whose `applyTo` matches no tracked path in
the repository silently enforces nothing (`STD-0001`).

Each instruction file must declare at least one `applyTo` pattern and bind to
at least one tracked file in the repository.
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INSTRUCTIONS = REPO / ".github" / "instructions"


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    )
    return out.stdout.split()


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Compile a VS Code `applyTo` glob (`**` matches zero or more segments)."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:[^/]+/)*"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "[^/]*"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    return re.compile("^" + out + "$")


def apply_to_patterns(text: str) -> list[str]:
    """Read `applyTo` from YAML frontmatter (scalar comma list or block list)."""
    parts = text.split("---")
    if len(parts) < 3:
        return []
    frontmatter = parts[1]
    scalar = re.search(r"^applyTo:[ \t]*(\S.*)$", frontmatter, re.M)
    if scalar:
        return [p.strip().strip("'\"") for p in scalar.group(1).split(",") if p.strip()]
    block = re.search(
        r"^applyTo:[ \t]*\n((?:[ \t]*-[ \t]*.+\n)+)", frontmatter, re.M
    )
    if block:
        return [
            line.strip().lstrip("-").strip().strip("'\"")
            for line in block.group(1).strip().split("\n")
        ]
    return []


def matches(pattern: str, files: list[str]) -> list[str]:
    regex = glob_to_regex(pattern)
    return [f for f in files if regex.match(f)]


class InstructionGlobTests(unittest.TestCase):
    def test_every_instruction_file_declares_an_applyto(self) -> None:
        files = sorted(INSTRUCTIONS.glob("*.instructions.md"))
        self.assertTrue(files, "expected at least one .github/instructions/*.instructions.md file")
        for path in files:
            with self.subTest(path.name):
                self.assertTrue(
                    apply_to_patterns(path.read_text(encoding="utf-8")),
                    f"{path.name} has no applyTo; it would never load",
                )

    def test_every_instruction_file_binds_to_a_tracked_file(self) -> None:
        files = tracked_files()
        for path in sorted(INSTRUCTIONS.glob("*.instructions.md")):
            with self.subTest(path.name):
                patterns = apply_to_patterns(path.read_text(encoding="utf-8"))
                hits = {p: matches(p, files) for p in patterns}
                self.assertTrue(
                    any(hits.values()),
                    f"{path.name} matches no tracked file: "
                    + ", ".join(f"{p!r} -> 0" for p in patterns)
                    + ". Repoint applyTo at what exists, or remove the file.",
                )

    def test_probe_a_dead_glob_is_detected(self) -> None:
        """Positive/negative control proving the matcher catches dead globs."""
        files = tracked_files()
        self.assertEqual(matches("skills/**/*.md", files), [])
        self.assertNotEqual(matches("docs/**/*.md", files), [])
        self.assertIn("docs/specs/0001-phase-1-bootstrap-and-layer-architecture.md", matches("docs/**/*.md", files))


if __name__ == "__main__":
    unittest.main()
