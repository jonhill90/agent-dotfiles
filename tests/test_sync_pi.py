"""Tests for the pi harness projection and its skill denylist."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SyncTestCase  # noqa: E402


class PiProjectionTests(SyncTestCase):
    def test_initializes_pi_dir_when_binary_on_path(self) -> None:
        self.syncer.pi_available = lambda: True
        self.syncer.project_pi()
        out = self.home / ".pi" / "agent" / "AGENTS.md"
        self.assertTrue(out.is_file())

    def test_apply_creates_neutral_skills_dir(self) -> None:
        self.syncer.apply(skip_fetch=True)
        self.assertTrue((self.home / ".agents" / "skills").is_dir())

    def test_projects_core_plus_overlay_when_pi_present(self) -> None:
        (self.home / ".pi" / "agent").mkdir(parents=True)
        self.syncer.project_pi()
        out = (self.home / ".pi" / "agent" / "AGENTS.md").read_text()
        self.assertIn(sync.SYNC_MARKER, out)
        self.assertIn("core rules", out)
        self.assertIn("pi rules", out)
        self.assertNotIn("description: test", out)  # frontmatter stripped

    def test_skipped_when_pi_absent(self) -> None:
        self.syncer.pi_available = lambda: False
        self.syncer.project_pi()
        self.assertFalse((self.home / ".pi" / "agent" / "AGENTS.md").exists())

    def test_refuses_to_overwrite_hand_authored_file(self) -> None:
        target = self.home / ".pi" / "agent" / "AGENTS.md"
        target.parent.mkdir(parents=True)
        target.write_text("my own pi instructions\n")
        self.syncer.project_pi()
        self.assertEqual(target.read_text(), "my own pi instructions\n")


class PiSkillDenylistTests(SyncTestCase):
    """Pi's Tier B lever is a `skills` denylist in ~/.pi/agent/settings.json,
    whose entries are paths: `-skills/<name>/SKILL.md`."""

    def test_excluded_skills_become_denylist_paths(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[codex]\nsanity-check\n", encoding="utf-8"
        )
        self.assertEqual(
            sync.pi_disabled_skills(self.repo), ["-skills/sanity-check/SKILL.md"]
        )

    def test_pi_scoped_skills_are_not_denied(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[pi]\nsanity-check\n", encoding="utf-8"
        )
        self.assertEqual(sync.pi_disabled_skills(self.repo), [])
