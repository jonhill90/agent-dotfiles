"""Tests for status/doctor reporting and native apply behaviour."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SYNC_MARKER, SyncTestCase  # noqa: E402


class StatusTests(SyncTestCase):
    def test_status_skips_uninstalled_harnesses(self) -> None:
        self.assertEqual(self.syncer.status(), 0)

    def test_status_flags_missing_file_when_harness_present(self) -> None:
        (self.home / ".claude").mkdir()
        self.assertEqual(self.syncer.status(), 1)


class ApplyOrderTests(SyncTestCase):
    def test_apply_compiles_root_files_and_tears_down_unused(self) -> None:
        stale = self.home / ".cursor" / "AGENTS.md"
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text(SYNC_MARKER + "\ngenerated\n")

        self.assertEqual(self.syncer.apply(skip_fetch=True), 0)
        self.assertFalse(stale.exists())
        self.assertTrue((self.home / ".claude" / "CLAUDE.md").is_file())
        self.assertTrue((self.home / ".codex" / "AGENTS.md").is_file())
        self.assertTrue((self.home / ".gemini" / "GEMINI.md").is_file())
        self.assertTrue((self.home / ".hermes" / "AGENTS.md").is_file())

    def test_apply_refuses_missing_sources_json(self) -> None:
        (self.repo / "sources.json").unlink()
        self.assertEqual(self.syncer.apply(skip_fetch=True), 2)


class DoctorTests(SyncTestCase):
    def test_flags_corporate_memory_vault(self) -> None:
        env = {
            "AGENT_MEMORY_VAULT": str(
                self.home / "Library/CloudStorage/OneDrive-Gentiva/vault"
            )
        }
        checks = dict(self.syncer.doctor_checks(env=env))
        self.assertFalse(checks["memory-vault-personal"][0])

    def test_accepts_personal_vault(self) -> None:
        vault = self.home / "Library/CloudStorage/OneDrive-Personal/vault"
        vault.mkdir(parents=True)
        env = {"AGENT_MEMORY_VAULT": str(vault)}
        checks = dict(self.syncer.doctor_checks(env=env))
        self.assertTrue(checks["memory-vault-personal"][0])

    def test_vault_set_but_missing_path_warns(self) -> None:
        env = {"AGENT_MEMORY_VAULT": str(self.home / "no-such-vault")}
        checks = dict(self.syncer.doctor_checks(env=env))
        ok, detail = checks["memory-vault-personal"]
        self.assertIsNone(ok)
        self.assertIn("does not exist", detail)

    def test_unset_vault_is_not_required(self) -> None:
        checks = dict(self.syncer.doctor_checks(env={}))
        self.assertNotIn("memory-vault-personal", checks)

    def test_missing_claude_harness_is_warning_not_failure(self) -> None:
        checks = dict(self.syncer.doctor_checks(env={}))
        ok, detail = checks["claude-root-file"]
        self.assertIsNone(ok)
        self.assertIn("not installed", detail)

    def test_harness_root_files_checked_when_installed(self) -> None:
        for harness in (".codex", ".copilot", ".gemini", ".hermes"):
            (self.home / harness).mkdir()
        checks = dict(self.syncer.doctor_checks(env={}))
        self.assertFalse(checks["codex-root-file"][0])
        self.assertFalse(checks["copilot-root-file"][0])
        self.assertFalse(checks["antigravity-root-file"][0])
        self.assertFalse(checks["hermes-root-file"][0])

        (self.home / ".codex" / "AGENTS.md").write_text(SYNC_MARKER + "\nx\n")
        (self.home / ".copilot" / "AGENTS.md").write_text(SYNC_MARKER + "\nx\n")
        (self.home / ".gemini" / "GEMINI.md").write_text("# hand-authored\n")
        (self.home / ".hermes" / "AGENTS.md").write_text(SYNC_MARKER + "\nx\n")
        checks = dict(self.syncer.doctor_checks(env={}))
        self.assertTrue(checks["codex-root-file"][0])
        self.assertTrue(checks["copilot-root-file"][0])
        self.assertTrue(checks["antigravity-root-file"][0])
        self.assertTrue(checks["hermes-root-file"][0])

    def test_uninstalled_harnesses_are_warnings(self) -> None:
        checks = dict(self.syncer.doctor_checks(env={}))
        self.assertIsNone(checks["codex-root-file"][0])
        self.assertIsNone(checks["copilot-root-file"][0])
        self.assertIsNone(checks["antigravity-root-file"][0])
        self.assertIsNone(checks["hermes-root-file"][0])

    def test_doctor_checks_git_cli_and_has_no_apm_checks(self) -> None:
        checks = dict(self.syncer.doctor_checks(env={}))
        self.assertIn("git-cli", checks)
        self.assertNotIn("apm-cli", checks)
        self.assertNotIn("cowork-pin", checks)
