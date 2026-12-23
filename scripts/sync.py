#!/usr/bin/env python3
"""agent-dotfiles native sync engine (pure Python 3 stdlib).

Commands:
  apply   fetch SHA-pinned sources -> sync canonical ~/.agents/skills ->
          symlink harness skill dirs (preserving foreign skills) ->
          compile global instructions + overlays -> teardown unused roots ->
          git commit-msg hook -> settings merges -> mcp merge -> state file
  status  report managed surfaces vs recorded state
  doctor  environment checks (git CLI, pinned sources, hooks, root files, MCP)
  remove  reverse only what sync recorded in state (preserving foreign files)

Python 3 stdlib only. Idempotent throughout.
"""

from __future__ import annotations

import argparse
import os
import subprocess  # noqa: F401 -- re-exported; tests patch sync.subprocess.run
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from sync_constants import (  # noqa: F401,E402 -- re-exported for callers/tests
    ABSENT,
    ALL_HARNESSES,
    CODEX_MCP_BEGIN,
    CODEX_MCP_END,
    CODEX_SKILLS_BEGIN,
    CODEX_SKILLS_END,
    HARNESS_ROOT_FILES,
    HARNESS_SKILL_DIRS,
    HEADLESS_EXCLUDED_CLAUDE_PLUGINS,
    MANAGED_ROOT_FILES,
    NEUTRAL_HARNESSES,
    OVERLAY_BEGIN,
    OVERLAY_END,
    OVERLAY_FILES,
    PROFILE_HARNESSES,
    PROFILES,
    SAFE_NAME_RE,
    SHA_RE,
    SYNC_MARKER,
    UNUSED_ROOT_FILES,
)
from sync_util import (  # noqa: F401 -- re-exported for callers/tests
    CORPORATE_MOUNT_HINTS,
    _description_of,
    deep_merge,
    ensure_within,
    is_corporate_mount,
    is_sync_managed,
    overlay_body,
    resolve_hook_commands,
    strip_frontmatter,
    validate_relative_subpath,
    validate_safe_name,
)
from sync_skills import (  # noqa: F401 -- re-exported for callers/tests
    BENCH_SECTION,
    SKILL_MODIFIERS,
    _parse_skill_roster,
    _split_modifier,
    benched_skills,
    claude_skill_overrides,
    codex_disabled_skills,
    copilot_disabled_skills,
    declared_skill_source_pins,
    load_default_skills,
    load_skill_roster,
    load_sources_manifest,
    neutral_union,
    pi_disabled_skills,
    roster_union,
    skill_modifiers,
    skill_source_names,
)
from sync_sources import SourcesMixin, read_git_head  # noqa: F401
from sync_core import SyncCoreMixin, default_profile  # noqa: F401
from sync_git_hooks import GitHooksMixin
from sync_pi import PiMixin
from sync_root_files import RootFilesMixin
from sync_settings_merge import SettingsMergeMixin
from sync_mcp import McpMixin
from sync_commands import CommandsMixin


class Sync(
    SyncCoreMixin,
    SourcesMixin,
    GitHooksMixin,
    PiMixin,
    RootFilesMixin,
    SettingsMergeMixin,
    McpMixin,
    CommandsMixin,
):
    """Native multi-harness sync engine assembled from responsibility mixins."""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["apply", "status", "doctor", "remove"])
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="preview planned changes without writing or deleting files",
    )
    parser.add_argument(
        "--profile",
        choices=sorted(PROFILES),
        default=None,
        help="machine profile (default: auto-detected from OS — mac on macOS, jumpbox on Linux)",
    )
    parser.add_argument(
        "--skip-fetch",
        action="store_true",
        help="skip git fetch and canonical skill copy (apply config/instructions/links only)",
    )
    args = parser.parse_args(argv)

    syncer = Sync(
        repo_root=Path(__file__).resolve().parents[1],
        profile=args.profile,
    )
    if args.command == "apply":
        return syncer.apply(dry_run=args.dry_run, skip_fetch=args.skip_fetch)
    if args.command == "status":
        return syncer.status()
    if args.command == "doctor":
        return syncer.doctor(env=dict(os.environ))
    return syncer.remove(dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
