"""Sync constructor, profile resolution, subprocess isolation, and state."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from sync_constants import PROFILES


def default_profile() -> str:
    """Resolve the default machine profile from the host platform."""
    return "mac" if sys.platform == "darwin" else "jumpbox"


class SyncCoreMixin:
    def __init__(
        self,
        repo_root: Path,
        home: Path | None = None,
        profile: str | None = None,
    ) -> None:
        self.repo = Path(repo_root)
        self.home = Path(home) if home else Path.home()
        self.state_file = self.home / ".agent-dotfiles" / "state.json"
        self.state = self._load_state()
        resolved_profile = (
            profile
            or (self.state.get("profile") if self.state.get("profile") in PROFILES else None)
            or default_profile()
        )
        if resolved_profile not in PROFILES:
            known = ", ".join(sorted(PROFILES))
            raise ValueError(
                f"unknown profile {resolved_profile!r}; expected one of: {known}"
            )
        self.profile = resolved_profile
        self.state.setdefault("profile", self.profile)
        # Every subprocess call (git fetch/checkout, git config) resolves
        # $HOME through self.home so sandboxed runs and tests can never touch
        # the caller's real $HOME.
        self.runner = self._run

    def _run(self, cmd: list[str], check: bool = False):
        env = {**os.environ, "HOME": str(self.home)}
        return subprocess.run(cmd, check=check, env=env)

    # -- state ------------------------------------------------------------

    def _load_state(self) -> dict:
        if self.state_file.is_file():
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        return {
            "version": 2,
            "settings": {},
            "mcp": {},
            "pi_agents_md": None,
            "root_files": [],
            "managed_skills": [],
            "harness_skill_links": {},
            "removed": [],
        }

    def save_state(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(
            json.dumps(self.state, indent=2) + "\n", encoding="utf-8"
        )
