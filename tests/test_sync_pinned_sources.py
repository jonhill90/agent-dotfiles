"""Tests for reporting SHA-pinned skill sources and detecting stale pins."""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SAMPLE_SHA, SyncTestCase  # noqa: E402

OTHER_SHA = "0ebaf91e6b2adc7ab2ac6e9aa86c8ddb099afd94"


class PinnedSourceReportingTests(SyncTestCase):
    def _write_cached_head(self, name: str, sha: str) -> None:
        git_dir = self.home / ".agent-dotfiles" / "sources" / name / ".git"
        git_dir.mkdir(parents=True, exist_ok=True)
        (git_dir / "HEAD").write_text(f"{sha}\n", encoding="utf-8")

    def test_pinned_skill_sources_reads_cached_git_head(self) -> None:
        self._write_cached_head("skills-public", SAMPLE_SHA)
        self.assertEqual(
            self.syncer.pinned_skill_sources(),
            [
                {
                    "name": "skills-public",
                    "repo_url": "https://github.com/jonhill90/skills.git",
                    "resolved_commit": SAMPLE_SHA,
                }
            ],
        )

    def test_pinned_skill_sources_empty_when_no_cache(self) -> None:
        self.assertEqual(self.syncer.pinned_skill_sources(), [])

    def test_status_prints_source_line_per_cached_dependency(self) -> None:
        self._write_cached_head("skills-public", SAMPLE_SHA)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.syncer.status()
        self.assertIn(
            f"[source] skills-public: https://github.com/jonhill90/skills.git@{SAMPLE_SHA[:8]}",
            buf.getvalue(),
        )


class StaleSkillSourcePinTests(SyncTestCase):
    def _write_cached_head(self, name: str, sha: str) -> None:
        git_dir = self.home / ".agent-dotfiles" / "sources" / name / ".git"
        git_dir.mkdir(parents=True, exist_ok=True)
        (git_dir / "HEAD").write_text(f"{sha}\n", encoding="utf-8")

    def test_stale_skill_source_pins_flags_mismatched_cache(self) -> None:
        self._write_cached_head("skills-public", OTHER_SHA)
        self.assertEqual(
            self.syncer.stale_skill_source_pins(),
            {"skills-public": (SAMPLE_SHA, OTHER_SHA)},
        )

    def test_stale_skill_source_pins_empty_when_matched(self) -> None:
        self._write_cached_head("skills-public", SAMPLE_SHA)
        self.assertEqual(self.syncer.stale_skill_source_pins(), {})

    def test_status_flags_stale_pin_between_applies(self) -> None:
        self._write_cached_head("skills-public", OTHER_SHA)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = self.syncer.status()
        output = buf.getvalue()
        self.assertIn(
            f"[stale-pin] skills-public: cached {OTHER_SHA[:8]}, "
            f"sources.json pins {SAMPLE_SHA[:8]}",
            output,
        )
        self.assertNotEqual(result, 0)

    def test_doctor_flags_stale_pin(self) -> None:
        self._write_cached_head("skills-public", OTHER_SHA)
        checks = dict(self.syncer.doctor_checks(env={}))
        ok, detail = checks["skill-source-skills-public"]
        self.assertFalse(ok)
        self.assertIn(SAMPLE_SHA[:8], detail)
