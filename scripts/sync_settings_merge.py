"""Live settings.json merge/restore, ownership-aware for list-valued keys."""

from __future__ import annotations

import json
from pathlib import Path

from sync_constants import ABSENT, HEADLESS_EXCLUDED_CLAUDE_PLUGINS, PROFILES
from sync_skills import claude_skill_overrides, copilot_disabled_skills, pi_disabled_skills
from sync_util import deep_merge, resolve_hook_commands


class SettingsMergeMixin:
    def merge_settings(
        self, fragment_name: str, live_path: Path, dry_run: bool = False
    ) -> None:
        fragment_file = self.repo / "settings" / fragment_name / "settings.json"
        if not fragment_file.is_file():
            return
        fragment = json.loads(fragment_file.read_text(encoding="utf-8"))
        if fragment_name == "claude":
            if PROFILES[self.profile]["headless"] and isinstance(
                fragment.get("enabledPlugins"), dict
            ):
                filtered_plugins = {
                    k: v
                    for k, v in fragment["enabledPlugins"].items()
                    if k not in HEADLESS_EXCLUDED_CLAUDE_PLUGINS
                }
                fragment = dict(fragment)
                if filtered_plugins:
                    fragment["enabledPlugins"] = filtered_plugins
                else:
                    fragment.pop("enabledPlugins", None)
            overrides = claude_skill_overrides(self.repo)
            if overrides:
                fragment = dict(fragment)
                fragment["skillOverrides"] = deep_merge(
                    fragment.get("skillOverrides", {}), overrides
                )
            if "hooks" in fragment:
                fragment = dict(fragment)
                fragment["hooks"] = resolve_hook_commands(fragment["hooks"], self.repo)
        if fragment_name == "pi":
            denied = pi_disabled_skills(self.repo)
            if denied:
                fragment = dict(fragment)
                fragment["skills"] = sorted(
                    set(fragment.get("skills", [])) | set(denied)
                )
        if fragment_name == "copilot":
            disabled = copilot_disabled_skills(self.repo)
            if disabled:
                fragment = dict(fragment)
                fragment["disabledSkills"] = sorted(
                    set(fragment.get("disabledSkills", [])) | set(disabled)
                )
        if not fragment and not self.state.get("settings_lists", {}).get(
            str(live_path)
        ):
            return

        if dry_run:
            print(f"[dry-run] merge {fragment_name} settings -> {live_path}")
            return

        live = {}
        if live_path.is_file():
            live = json.loads(live_path.read_text(encoding="utf-8"))

        previous = self.state["settings"].setdefault(str(live_path), {})
        for key in fragment:
            if key not in previous:
                previous[key] = live.get(key, ABSENT)

        owned = self.state.setdefault("settings_lists", {}).setdefault(
            str(live_path), {}
        )
        merged = deep_merge(live, fragment)
        list_keys = {k for k, v in fragment.items() if isinstance(v, list)}
        list_keys |= set(owned)
        for key in list_keys:
            wanted = fragment.get(key, [])
            if not isinstance(wanted, list):
                continue
            foreign = [
                entry for entry in live.get(key, [])
                if entry not in owned.get(key, [])
            ]
            merged[key] = sorted(set(foreign) | set(wanted))
            owned[key] = sorted(set(wanted))

        if "hooks" in fragment or "hooks" in owned:
            fragment_hooks = fragment.get("hooks", {})
            live_hooks = live.get("hooks", {})
            owned_hooks = owned.setdefault("hooks", {})
            merged_hooks = dict(live_hooks)
            for event in set(fragment_hooks) | set(owned_hooks):
                wanted_entries = fragment_hooks.get(event, [])
                owned_entries = owned_hooks.get(event, [])
                foreign_entries = [
                    entry for entry in live_hooks.get(event, [])
                    if entry not in owned_entries
                ]
                merged_hooks[event] = foreign_entries + wanted_entries
                owned_hooks[event] = wanted_entries
            merged["hooks"] = merged_hooks

        live_path.parent.mkdir(parents=True, exist_ok=True)
        live_path.write_text(
            json.dumps(merged, indent=2) + "\n",
            encoding="utf-8",
        )

    def restore_settings(self, live_path: Path) -> None:
        """Put one settings file back as it was before the sync touched it."""
        previous = self.state.get("settings", {}).get(str(live_path))
        if previous is None or not live_path.is_file():
            return
        live = json.loads(live_path.read_text(encoding="utf-8"))
        for key, value in previous.items():
            if value == ABSENT:
                live.pop(key, None)
            else:
                live[key] = value
        live_path.write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
        self.state.get("settings", {}).pop(str(live_path), None)
        self.state.get("settings_lists", {}).pop(str(live_path), None)
