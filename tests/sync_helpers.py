"""Shared fixtures for tests/test_sync_*.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

SYNC_MARKER = sync.SYNC_MARKER
SAMPLE_SHA = "dc7989df24790858f510aa98f8f6d03ca0c48435"


def make_git_skill_source(
    root: Path,
    skills: dict[str, str],
    repo_name: str = "skills-upstream",
) -> tuple[Path, str]:
    """Create a real local git repository containing `skills/<name>/SKILL.md`
    and return `(repo_path, 40-char commit SHA)`."""
    src_repo = root / repo_name
    src_repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=src_repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=src_repo,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=src_repo,
        check=True,
    )
    for name, description in skills.items():
        skill_dir = src_repo / "skills" / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n",
            encoding="utf-8",
        )
    subprocess.run(["git", "add", "."], cwd=src_repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init skills"], cwd=src_repo, check=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=src_repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return src_repo, sha


def make_repo(root: Path, sources: list[dict[str, str]] | None = None) -> Path:
    repo = root / "repo"
    (repo / "instructions" / "overlays").mkdir(parents=True)
    manifest = {
        "version": 1,
        "sources": sources
        if sources is not None
        else [
            {
                "name": "skills-public",
                "git": "https://github.com/jonhill90/skills.git",
                "ref": SAMPLE_SHA,
                "skills_path": "skills",
            }
        ],
    }
    (repo / "sources.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (repo / "instructions" / "global.instructions.md").write_text(
        "---\ndescription: test\n---\n\n# Global\n\ncore rules\n",
        encoding="utf-8",
    )
    (repo / "instructions" / "overlays" / "pi.md").write_text(
        "# Pi Overlay\n\npi rules\n", encoding="utf-8"
    )
    (repo / "settings" / "claude").mkdir(parents=True)
    (repo / "settings" / "pi").mkdir(parents=True)
    (repo / "settings" / "default-skills.txt").write_text(
        "github-cli\nmemory-conventions\n", encoding="utf-8"
    )
    (repo / "settings" / "claude" / "settings.json").write_text("{}\n")
    (repo / "settings" / "pi" / "settings.json").write_text("{}\n")
    (repo / "settings" / "copilot").mkdir(parents=True)
    (repo / "settings" / "copilot" / "settings.json").write_text("{}\n")
    (repo / "settings" / "mcp").mkdir(parents=True)
    (repo / "settings" / "mcp" / "servers.json").write_text(
        json.dumps({"mcpServers": {}}) + "\n"
    )
    (repo / "hooks").mkdir(parents=True)
    hook = repo / "hooks" / "no-coauthor-trailer"
    hook.write_text(
        "#!/bin/sh\n"
        "grep -Ei '^co-authored-by:' \"$1\" >/dev/null 2>&1 && exit 1\n"
        "exit 0\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)
    return repo


class SyncTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.repo = make_repo(self.root)
        self.syncer = sync.Sync(repo_root=self.repo, home=self.home, profile="mac")

    def tearDown(self) -> None:
        self._tmp.cleanup()
