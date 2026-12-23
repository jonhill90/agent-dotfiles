"""Tests for drift reporting on canonical skill identities and compiled instructions."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SAMPLE_SHA, SYNC_MARKER, SyncTestCase  # noqa: E402


class SharedPathIdentityTests(SyncTestCase):
    """Rostered skills deployed in `~/.agents/skills/` must match the pinned
    source cache under `~/.agent-dotfiles/sources/<name>/`."""

    SOURCE_NAME = "skills-public"

    def _deploy(self, name: str, description: str) -> None:
        d = self.home / ".agents" / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description}\n---\n\nbody\n",
            encoding="utf-8",
        )

    def _source(self, name: str, description: str, body: str = "body") -> None:
        d = (
            self.home
            / ".agent-dotfiles"
            / "sources"
            / self.SOURCE_NAME
            / "skills"
            / name
        )
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n",
            encoding="utf-8",
        )

    def test_substituted_skill_is_reported(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self._source("github-cli", "Manage GitHub via CLI.")
        self._deploy("github-cli", "Totally different thing from elsewhere.")
        self.assertEqual(self.syncer.neutral_identity(), ["github-cli"])

    def test_matching_deployment_is_silent(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self._source("github-cli", "Manage GitHub via CLI.")
        self._deploy("github-cli", "Manage GitHub via CLI.")
        self.assertEqual(self.syncer.neutral_identity(), [])

    def test_absent_skill_is_not_a_mismatch(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self._source("github-cli", "Manage GitHub via CLI.")
        self.assertEqual(self.syncer.neutral_identity(), [])

    def test_unlocatable_source_fails_closed(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self._deploy("github-cli", "Manage GitHub via CLI.")
        mismatches = self.syncer.neutral_identity()
        self.assertEqual(len(mismatches), 1)
        self.assertIn("github-cli", mismatches[0])

    def test_empty_sources_manifest_with_deployed_skill_fails_closed(self) -> None:
        (self.repo / "sources.json").write_text(
            json.dumps({"version": 1, "sources": []}), encoding="utf-8"
        )
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self._deploy("github-cli", "Manage GitHub via CLI.")
        mismatches = self.syncer.neutral_identity()
        self.assertEqual(len(mismatches), 1)
        self.assertIn("github-cli", mismatches[0])


class ProjectedInstructionsDriftTests(SyncTestCase):
    def _overlay(self, name: str, body: str) -> None:
        d = self.repo / "instructions" / "overlays"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.md").write_text(body, encoding="utf-8")

    def _deployed_root(self, rel: Path, overlay_text: str | None) -> Path:
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        core = sync.strip_frontmatter(
            (self.repo / "instructions" / "global.instructions.md").read_text(
                encoding="utf-8"
            )
        ).strip()
        text = f"{SYNC_MARKER}\n\n{core}\n"
        if overlay_text is not None:
            text += (
                "\n"
                + sync.OVERLAY_BEGIN
                + "\n\n"
                + overlay_text
                + "\n\n"
                + sync.OVERLAY_END
                + "\n"
            )
        path.write_text(text, encoding="utf-8")
        return path

    def test_stale_overlay_is_reported(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nnew rule.\n")
        path = self._deployed_root(sync.HARNESS_ROOT_FILES["copilot"][0], "old rule.")
        self.assertEqual(self.syncer.instructions_drift(), [str(path)])

    def test_stale_core_instructions_is_reported(self) -> None:
        path = self.home / ".claude" / "CLAUDE.md"
        path.parent.mkdir(parents=True)
        path.write_text(f"{SYNC_MARKER}\n\noutdated core\n", encoding="utf-8")
        self.assertEqual(self.syncer.instructions_drift(), [str(path)])

    def test_matching_deployment_is_silent(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nthe rule.\n")
        self._deployed_root(sync.HARNESS_ROOT_FILES["copilot"][0], "the rule.")
        self.assertEqual(self.syncer.instructions_drift(), [])

    def test_copilot_instructions_md_is_checked_independently_of_agents_md(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nnew rule.\n")
        agents_md, copilot_instructions = sync.HARNESS_ROOT_FILES["copilot"]
        self._deployed_root(agents_md, "new rule.")
        stale = self._deployed_root(copilot_instructions, "old rule.")
        self.assertEqual(self.syncer.instructions_drift(), [str(stale)])

    def test_never_applied_root_file_is_not_reported(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nnew rule.\n")
        self.assertEqual(self.syncer.instructions_drift(), [])

    def test_emptied_overlay_still_present_on_disk_is_reported(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nIntentionally empty.\n")
        path = self._deployed_root(sync.HARNESS_ROOT_FILES["copilot"][0], "old rule.")
        self.assertEqual(self.syncer.instructions_drift(), [str(path)])

    def _write_pi_root(self, text: str) -> Path:
        pi_dir = self.home / ".pi" / "agent"
        pi_dir.mkdir(parents=True, exist_ok=True)
        path = pi_dir / "AGENTS.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_stale_pi_root_is_reported(self) -> None:
        path = self._write_pi_root(f"{SYNC_MARKER}\n\nstale core\n")
        self.assertEqual(self.syncer.instructions_drift(), [str(path)])

    def test_matching_pi_root_is_silent(self) -> None:
        self._write_pi_root(self.syncer.render_root_file("pi"))
        self.assertEqual(self.syncer.instructions_drift(), [])

    def test_hand_authored_root_is_not_reported(self) -> None:
        self._write_pi_root("hand-authored content, no marker\n")
        gemini = self.home / ".gemini" / "GEMINI.md"
        gemini.parent.mkdir(parents=True)
        gemini.write_text("# Hand-authored rules\n", encoding="utf-8")
        self.assertEqual(self.syncer.instructions_drift(), [])

    def test_status_reports_the_drift_as_an_issue(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nnew rule.\n")
        self._deployed_root(sync.HARNESS_ROOT_FILES["copilot"][0], "old rule.")
        self.assertEqual(self.syncer.status(), 1)

    def test_doctor_reports_the_drift(self) -> None:
        self._overlay("copilot", "# Copilot Overlay\n\nnew rule.\n")
        path = self._deployed_root(sync.HARNESS_ROOT_FILES["copilot"][0], "old rule.")
        checks = dict(self.syncer.doctor_checks(env={}))
        ok, detail = checks["instructions-drift"]
        self.assertFalse(ok)
        self.assertIn(str(path), detail)

    def test_doctor_is_clean_when_nothing_deployed(self) -> None:
        checks = dict(self.syncer.doctor_checks(env={}))
        ok, detail = checks["instructions-drift"]
        self.assertTrue(ok)
        self.assertIn("match the repo", detail)
