"""Tests that git subprocess calls are always isolated to the sandboxed HOME."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SyncTestCase  # noqa: E402


class SubprocessIsolationTests(SyncTestCase):
    """Every subprocess call Sync makes must see HOME=str(self.home), never
    the operator's real $HOME."""

    def test_default_runner_passes_isolated_home(self) -> None:
        calls = []

        def fake_subprocess_run(cmd, check=False, env=None):
            calls.append((cmd, env))

            class R:
                returncode = 0

            return R()

        with mock.patch("sync.subprocess.run", fake_subprocess_run):
            self.syncer.runner(["git", "--version"], check=False)

        self.assertEqual(len(calls), 1)
        _, env = calls[0]
        self.assertIsNotNone(env)
        self.assertEqual(env["HOME"], str(self.home))
        self.assertNotEqual(env["HOME"], str(Path.home()))

    def test_apply_never_launches_git_against_real_home(self) -> None:
        seen_homes = []

        def fake_subprocess_run(cmd, check=False, env=None):
            seen_homes.append(env.get("HOME") if env else None)

            class R:
                returncode = 0

            return R()

        with mock.patch("sync.subprocess.run", fake_subprocess_run):
            self.syncer.apply(skip_fetch=True)

        self.assertTrue(seen_homes)
        for home in seen_homes:
            self.assertEqual(home, str(self.home))
            self.assertNotEqual(home, str(Path.home()))

    def test_default_runner_is_isolated_wrapper_not_raw_subprocess_run(self) -> None:
        fresh = sync.Sync(repo_root=self.repo, home=self.home, profile="mac")
        self.assertEqual(fresh.runner, fresh._run)
        self.assertEqual(fresh.runner.__func__, sync.Sync._run)
        self.assertNotEqual(fresh.runner.__func__, subprocess.run)
