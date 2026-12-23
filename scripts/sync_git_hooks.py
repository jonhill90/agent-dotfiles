"""Machine-global git commit-msg hook install."""

from __future__ import annotations

import shutil
from pathlib import Path


class GitHooksMixin:
    def git_hooks_dir(self) -> Path:
        return self.home / ".git-hooks"

    def configured_hooks_path(self) -> str:
        """Read global `core.hooksPath` directly from ~/.gitconfig."""
        gitconfig = self.home / ".gitconfig"
        if not gitconfig.is_file():
            return ""
        section = None
        for line in gitconfig.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped[1:-1].strip()
                continue
            if section == "core" and "=" in stripped:
                key, _, value = stripped.partition("=")
                if key.strip() == "hooksPath":
                    return value.strip()
        return ""

    def install_git_hooks(self, dry_run: bool = False) -> tuple[bool, str]:
        """Install hooks/no-coauthor-trailer as the machine-global git
        commit-msg hook via `core.hooksPath`. Never clobbers an existing custom
        hooksPath."""
        source = self.repo / "hooks" / "no-coauthor-trailer"
        if not source.is_file():
            return False, "hooks/no-coauthor-trailer missing from repo"
        target_dir = self.git_hooks_dir()
        target = target_dir / "commit-msg"
        existing = self.configured_hooks_path()
        if existing and existing != str(target_dir):
            return (
                False,
                f"core.hooksPath already set to {existing}, not overwriting",
            )
        if dry_run:
            print(f"[dry-run] install git commit-msg hook -> {target}")
            if existing != str(target_dir):
                print(f"[dry-run] git config --global core.hooksPath {target_dir}")
            return True, str(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o755)
        if existing != str(target_dir):
            self.runner(
                ["git", "config", "--global", "core.hooksPath", str(target_dir)],
                check=True,
            )
        return True, str(target_dir)
