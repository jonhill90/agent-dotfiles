"""Tests for teardown of marker-owned unused root files."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SYNC_MARKER, SyncTestCase  # noqa: E402


class TeardownTests(SyncTestCase):
    def test_removes_only_marker_owned_unused_root_files(self) -> None:
        cursor = self.home / ".cursor" / "AGENTS.md"
        cursor.parent.mkdir(parents=True)
        cursor.write_text(SYNC_MARKER + "\ngenerated\n")
        kiro = self.home / ".kiro" / "AGENTS.md"
        kiro.parent.mkdir(parents=True)
        kiro.write_text("hand authored\n")
        claude = self.home / ".claude" / "CLAUDE.md"
        claude.parent.mkdir(parents=True)
        claude.write_text(SYNC_MARKER + "\ngenerated\n")

        removed = self.syncer.teardown_unused_root_files()

        self.assertFalse(cursor.exists())
        self.assertTrue(kiro.exists())  # no marker -> untouched
        self.assertTrue(claude.exists())  # managed harness -> kept
        self.assertIn(cursor, removed)

    def test_never_deletes_antigravity_or_hermes_root_files(self) -> None:
        protected = (
            self.home / ".gemini" / "GEMINI.md",
            self.home / ".gemini" / "antigravity-cli" / "AGENTS.md",
            self.home / ".hermes" / "AGENTS.md",
        )
        for path in protected:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(SYNC_MARKER + "\nmanaged\n")

        removed = self.syncer.teardown_unused_root_files()

        self.assertEqual(removed, [])
        for path in protected:
            self.assertTrue(path.exists(), f"{path} must never be deleted by teardown")
        for rel in (
            Path(".gemini/GEMINI.md"),
            Path(".gemini/antigravity-cli/AGENTS.md"),
            Path(".hermes/AGENTS.md"),
        ):
            self.assertNotIn(rel, sync.UNUSED_ROOT_FILES)
