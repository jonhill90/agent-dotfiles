"""The `apply`/`status`/`doctor`/`remove` CLI commands and drift reports."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from sync_constants import (
    ABSENT,
    ALL_HARNESSES,
    HARNESS_ROOT_FILES,
    MANAGED_ROOT_FILES,
    UNUSED_ROOT_FILES,
)
from sync_skills import (
    load_default_skills,
    load_skill_roster,
    load_sources_manifest,
    roster_union,
)
from sync_util import (
    _description_of,
    ensure_within,
    is_corporate_mount,
    is_sync_managed,
    no_symlink_components_under,
)


class CommandsMixin:
    def apply(self, dry_run: bool = False, skip_fetch: bool = False) -> int:
        if not (self.repo / "sources.json").is_file():
            print(f"ERROR: {self.repo} is missing sources.json (not agent-dotfiles repo)")
            return 2

        if not dry_run:
            (self.home / ".agents" / "skills").mkdir(parents=True, exist_ok=True)

        if not skip_fetch:
            ok, errors = self.fetch_sources(dry_run=dry_run)
            if not ok:
                for err in errors:
                    print(f"ERROR: {err}")
                return 1
            skills_ok, missing = self.sync_canonical_skills(dry_run=dry_run)
            if not skills_ok:
                print(
                    "ERROR: rostered skill(s) not found in pinned sources: "
                    + ", ".join(missing)
                )
                return 1

        self.sync_harness_skill_links(profile=self.profile, dry_run=dry_run)
        compiled = self.compile_root_files(profile=self.profile, dry_run=dry_run)
        removed = self.teardown_unused_root_files(dry_run=dry_run)
        hooks_ok, hooks_detail = self.install_git_hooks(dry_run=dry_run)
        if not hooks_ok:
            print(f"[warn] git hooks not installed: {hooks_detail}")
        pi = self.project_pi(dry_run=dry_run)
        self.merge_settings(
            "claude", self.home / ".claude" / "settings.json", dry_run=dry_run
        )
        self.merge_settings(
            "pi", self.home / ".pi" / "agent" / "settings.json", dry_run=dry_run
        )
        if (self.home / ".copilot").is_dir():
            self.merge_settings(
                "copilot", self.home / ".copilot" / "settings.json", dry_run=dry_run
            )
        self.merge_mcp(dry_run=dry_run)
        self.merge_codex_skills(dry_run=dry_run)
        self.merge_codex_mcp(dry_run=dry_run)
        self.merge_copilot_mcp(dry_run=dry_run)

        if dry_run:
            print(
                f"[dry-run] apply preview complete "
                f"(profile: {self.profile}, compiled: {len(compiled)}, "
                f"teardown: {len(removed)}, pi: {bool(pi)})"
            )
            return 0

        self.state["repo"] = str(self.repo)
        self.state["profile"] = self.profile
        self.save_state()
        print(
            f"[ok] apply complete "
            f"(profile: {self.profile}, compiled: {len(compiled)}, "
            f"teardown: {len(removed)}, pi: {bool(pi)})"
        )
        return 0

    def status(self) -> int:
        issues = 0
        print(f"[profile] {self.profile}")
        shared, sections = load_skill_roster(self.repo)
        for harness, names in sorted(self.roster_report().items()):
            scoped = len(names) - len(shared)
            suffix = f" ({len(shared)} shared + {scoped} scoped)" if sections else ""
            print(f"[roster] {harness}: {len(names)} skill(s){suffix}")

        for source in self.pinned_skill_sources():
            short_sha = source["resolved_commit"][:8]
            print(f"[source] {source['name']}: {source['repo_url']}@{short_sha}")
        for name, (declared_ref, resolved) in sorted(
            self.stale_skill_source_pins().items()
        ):
            print(
                f"[stale-pin] {name}: cached {resolved[:8]}, "
                f"sources.json pins {declared_ref[:8]}"
            )
            issues += 1

        drift = self.neutral_drift()
        if drift:
            print(f"[drift] ~/.agents/skills: retired managed skill(s) {', '.join(drift)}")
            issues += 1
        substituted = self.neutral_identity()
        if substituted:
            print(
                "[substituted] ~/.agents/skills: not our copy -- "
                f"{', '.join(substituted)}"
            )
            issues += 1

        for relative in MANAGED_ROOT_FILES:
            path = self.home / relative
            if not path.parent.is_dir():
                print(f"[skip] {path} (harness not installed)")
                continue
            if not path.is_file():
                print(f"[missing] {path}")
                issues += 1
            elif not is_sync_managed(path.read_text(encoding="utf-8")):
                print(f"[custom] {path} (hand-authored, preserved)")
            else:
                print(f"[ok] {path}")

        for path in self.instructions_drift():
            print(f"[drift] {path}: deployed content does not match the repo")
            issues += 1

        for relative in UNUSED_ROOT_FILES:
            path = self.home / relative
            if path.is_file() and is_sync_managed(path.read_text(encoding="utf-8")):
                print(f"[stale] {path} (marker-owned, unused harness)")
                issues += 1

        pi = self.state.get("pi_agents_md")
        if pi:
            print(f"[ok] {pi}" if Path(pi).is_file() else f"[missing] {pi}")

        declared = self.declared_mcp_servers()
        if declared:
            surfaces: list[tuple[str, set[str]]] = []
            claude_json = self.home / ".claude.json"
            if claude_json.is_file():
                names = set(
                    json.loads(claude_json.read_text(encoding="utf-8")).get(
                        "mcpServers", {}
                    )
                )
                surfaces.append(("claude", names))
            codex_toml = self.home / ".codex" / "config.toml"
            if codex_toml.parent.is_dir():
                text = (
                    codex_toml.read_text(encoding="utf-8")
                    if codex_toml.is_file()
                    else ""
                )
                names = {n for n in declared if f"[mcp_servers.{n}]" in text}
                surfaces.append(("codex", names))
            copilot_json = self.home / ".copilot" / "mcp-config.json"
            if (self.home / ".copilot").is_dir():
                names = set()
                if copilot_json.is_file():
                    names = set(
                        json.loads(copilot_json.read_text(encoding="utf-8")).get(
                            "mcpServers", {}
                        )
                    )
                surfaces.append(("copilot", names))
            for surface, present in surfaces:
                for name in sorted(declared):
                    if name in present:
                        print(f"[ok] mcp:{surface}:{name}")
                    else:
                        print(f"[missing] mcp:{surface}:{name} (declared, not projected)")
                        issues += 1

        print(f"{issues} issue(s)")
        return 1 if issues else 0

    def roster_report(self) -> dict[str, list[str]]:
        """Each harness's resolved roster."""
        return {
            harness: load_default_skills(self.repo, harness)
            for harness in ALL_HARNESSES
        }

    def neutral_drift(self) -> list[str]:
        """Managed canonical skills in `~/.agents/skills` that left the roster."""
        wanted = set(roster_union(self.repo))
        managed = set(self.state.get("managed_skills", [])) | set(
            self.state.get("neutral_skills", [])
        )
        return sorted(managed - wanted)

    def neutral_identity(self) -> list[str]:
        """Roster skills in `~/.agents/skills` whose deployed copy disagrees
        with our pinned source cache.

        Foreign skills (names outside `roster_union`) are ignored by design so
        external tools and operator-installed skills coexist safely.
        """
        entries = load_sources_manifest(self.repo)
        cache_root = self.sources_cache_dir()
        mismatched: list[str] = []
        for name in roster_union(self.repo):
            deployed = self.home / ".agents" / "skills" / name / "SKILL.md"
            if not deployed.is_file():
                continue
            source = next(
                (
                    candidate
                    for entry in entries
                    if entry["name"]
                    and (
                        candidate := cache_root
                        / entry["name"]
                        / entry["skills_path"]
                        / name
                        / "SKILL.md"
                    ).is_file()
                ),
                None,
            )
            if source is None:
                source_names = ", ".join(e["name"] for e in entries if e["name"])
                mismatched.append(
                    f"{name} (source unlocatable under {cache_root}"
                    f"/{{{source_names or 'no pinned skill sources in sources.json'}}})"
                )
                continue
            if _description_of(deployed) != _description_of(source):
                mismatched.append(name)
        return mismatched

    def doctor_checks(self, env: dict) -> list[tuple[str, tuple[bool | None, str]]]:
        checks: list[tuple[str, tuple[bool | None, str]]] = []
        checks.append(("profile", (True, self.profile)))

        drift = self.neutral_drift()
        substituted = self.neutral_identity()
        if drift or substituted:
            parts = []
            if drift:
                parts.append(f"managed, removed on next apply: {', '.join(drift)}")
            if substituted:
                parts.append(
                    "not our copy, deployed under a managed name: "
                    + ", ".join(substituted)
                )
            message = "~/.agents/skills — " + "; ".join(parts)
        else:
            message = "~/.agents/skills matches managed roster (foreign skills preserved)"
        checks.append(
            ("neutral-roster-drift", (not (drift or substituted), message))
        )

        instructions_drift = self.instructions_drift()
        checks.append(
            (
                "instructions-drift",
                (
                    not instructions_drift,
                    "deployed instructions/overlays match the repo"
                    if not instructions_drift
                    else "deployed content does not match the repo, run "
                    "`sync.py apply` to refresh: " + ", ".join(instructions_drift),
                ),
            )
        )

        checks.append(("git-cli", (shutil.which("git") is not None, "git on PATH")))

        hook_target = self.git_hooks_dir() / "commit-msg"
        hook_source = self.repo / "hooks" / "no-coauthor-trailer"
        hooks_path = self.configured_hooks_path()
        if hooks_path != str(self.git_hooks_dir()):
            checks.append(
                (
                    "no-coauthor-trailer-hook",
                    (
                        False,
                        "core.hooksPath is "
                        f"{hooks_path or '(unset)'}, expected "
                        f"{self.git_hooks_dir()} — run `sync.py apply`",
                    ),
                )
            )
        elif not hook_target.is_file() or (
            hook_source.is_file()
            and hook_target.read_bytes() != hook_source.read_bytes()
        ):
            checks.append(
                (
                    "no-coauthor-trailer-hook",
                    (
                        False,
                        f"{hook_target} missing or stale — run `sync.py apply`",
                    ),
                )
            )
        else:
            checks.append(("no-coauthor-trailer-hook", (True, str(hook_target))))

        vault = env.get("AGENT_MEMORY_VAULT")
        if vault:
            if is_corporate_mount(vault):
                checks.append(
                    (
                        "memory-vault-personal",
                        (False, f"memory vault on a corporate mount: {vault}"),
                    )
                )
            elif not Path(vault).is_dir():
                checks.append(
                    (
                        "memory-vault-personal",
                        (
                            None,
                            f"AGENT_MEMORY_VAULT path does not exist ({vault}); "
                            "deprecated and safe to unset",
                        ),
                    )
                )
            else:
                checks.append(("memory-vault-personal", (True, vault)))

        sources = self.pinned_skill_sources()
        stale_pins = self.stale_skill_source_pins()
        if not sources:
            checks.append(
                (
                    "skill-sources",
                    (None, "no cached skill sources yet (run `sync.py apply`)"),
                )
            )
        else:
            for source in sources:
                name = source["name"]
                short_sha = source["resolved_commit"][:8]
                if name in stale_pins:
                    declared_ref, _ = stale_pins[name]
                    checks.append(
                        (
                            f"skill-source-{name}",
                            (
                                False,
                                f"{source['repo_url']}@{short_sha} "
                                f"(sources.json pins {declared_ref[:8]})",
                            ),
                        )
                    )
                else:
                    checks.append(
                        (
                            f"skill-source-{name}",
                            (True, f"{source['repo_url']}@{short_sha}"),
                        )
                    )

        fragment_file = self.mcp_fragment_file()
        if fragment_file.is_file():
            text = fragment_file.read_text(encoding="utf-8")
            for var in sorted(set(re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", text))):
                if env.get(var):
                    checks.append((f"mcp-env-{var}", (True, f"{var} set")))
                else:
                    checks.append(
                        (
                            f"mcp-env-{var}",
                            (
                                None,
                                f"{var} referenced by settings/mcp/servers.json"
                                " but not set",
                            ),
                        )
                    )

        for harness, root in (
            ("claude", Path(".claude/CLAUDE.md")),
            ("codex", Path(".codex/AGENTS.md")),
            ("antigravity", Path(".gemini/GEMINI.md")),
            ("hermes", Path(".hermes/AGENTS.md")),
            ("copilot", Path(".copilot/AGENTS.md")),
        ):
            root_file = self.home / root
            if not root_file.parent.is_dir():
                checks.append(
                    (f"{harness}-root-file", (None, f"{harness} not installed"))
                )
            elif not root_file.is_file():
                checks.append((f"{harness}-root-file", (False, f"missing: {root_file}")))
            elif is_sync_managed(root_file.read_text(encoding="utf-8")):
                checks.append((f"{harness}-root-file", (True, str(root_file))))
            else:
                checks.append(
                    (
                        f"{harness}-root-file",
                        (True, f"{root_file} (hand-authored, preserved)"),
                    )
                )

        return checks

    def doctor(self, env: dict) -> int:
        failed = 0
        for name, (ok, detail) in self.doctor_checks(env=env):
            if ok is True:
                print(f"[pass] {name}: {detail}")
            elif ok is None:
                print(f"[warn] {name}: {detail}")
            else:
                print(f"[FAIL] {name}: {detail}")
                failed += 1
        return 1 if failed else 0

    def _is_allowed_state_file(
        self, path: Path, allowed_rel_targets: set[Path], label: str
    ) -> bool:
        """Verify a persisted state path is a real non-symlink file with no
        symlinked parent components under `self.home`, matching one of the
        exact allowed relative destinations (never resolving allowlist entries
        through symlinks)."""
        if not no_symlink_components_under(self.home, path):
            print(f"[warn] ignoring symlinked or out-of-home state target ({label}): {path}")
            return False
        home_resolved = self.home.resolve(strict=False)
        try:
            ensure_within(home_resolved, path, label=label)
        except ValueError:
            print(f"[warn] ignoring out-of-home state target ({label}): {path}")
            return False
        allowed_abs = {home_resolved / rel for rel in allowed_rel_targets}
        if path.resolve(strict=False) not in allowed_abs:
            print(f"[warn] ignoring unexpected state target ({label}): {path}")
            return False
        return path.is_file()

    def remove(self, dry_run: bool = False) -> int:
        allowed_pi = {Path(".pi/agent/AGENTS.md")}
        allowed_roots = {
            rel for rels in HARNESS_ROOT_FILES.values() for rel in rels
        }
        allowed_settings = {
            Path(".claude/settings.json"),
            Path(".pi/agent/settings.json"),
            Path(".copilot/settings.json"),
        }
        allowed_mcp = {
            Path(".claude.json"),
            Path(".copilot/mcp-config.json"),
        }
        allowed_codex = {Path(".codex/config.toml")}

        pi = self.state.get("pi_agents_md")
        if pi:
            pi_path = Path(pi)
            if self._is_allowed_state_file(pi_path, allowed_pi, "pi_agents_md"):
                if is_sync_managed(pi_path.read_text(encoding="utf-8")):
                    if dry_run:
                        print(f"[dry-run] remove {pi}")
                    else:
                        pi_path.unlink()
        if not dry_run:
            self.state["pi_agents_md"] = None

        for root_str in list(self.state.get("root_files", [])):
            root_path = Path(root_str)
            if self._is_allowed_state_file(root_path, allowed_roots, "root_files"):
                if is_sync_managed(root_path.read_text(encoding="utf-8")):
                    if dry_run:
                        print(f"[dry-run] remove {root_path}")
                    else:
                        root_path.unlink()
        if not dry_run:
            self.state["root_files"] = []

        self.remove_managed_skills(dry_run=dry_run)

        for live_path_str, previous in self.state.get("settings", {}).items():
            live_path = Path(live_path_str)
            if not self._is_allowed_state_file(live_path, allowed_settings, "settings"):
                continue
            if dry_run:
                print(f"[dry-run] restore settings in {live_path}")
                continue
            live = json.loads(live_path.read_text(encoding="utf-8"))
            for key, value in previous.items():
                if value == ABSENT:
                    live.pop(key, None)
                else:
                    live[key] = value
            live_path.write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
        if not dry_run:
            self.state["settings"] = {}
            self.state["settings_lists"] = {}

        for live_path_str, previous in self.state.get("mcp", {}).items():
            live_path = Path(live_path_str)
            if not self._is_allowed_state_file(live_path, allowed_mcp, "mcp"):
                continue
            if dry_run:
                print(f"[dry-run] restore MCP servers in {live_path}")
                continue
            live = json.loads(live_path.read_text(encoding="utf-8"))
            servers = live.get("mcpServers", {})
            for name, value in previous.items():
                if value == ABSENT:
                    servers.pop(name, None)
                else:
                    servers[name] = value
            live["mcpServers"] = servers
            live_path.write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
        if not dry_run:
            self.state["mcp"] = {}

        codex_config = self.state.get("codex_mcp")
        if codex_config:
            path = Path(codex_config)
            if self._is_allowed_state_file(path, allowed_codex, "codex_mcp"):
                if dry_run:
                    print(f"[dry-run] strip codex MCP block in {codex_config}")
                else:
                    path.write_text(
                        self._strip_codex_block(path.read_text(encoding="utf-8")),
                        encoding="utf-8",
                    )
        if not dry_run:
            self.state["codex_mcp"] = None

        for overlay_root in self.state.get("overlays") or []:
            path = Path(overlay_root)
            if self._is_allowed_state_file(path, allowed_roots, "overlays"):
                if dry_run:
                    print(f"[dry-run] strip overlay block in {path}")
                else:
                    path.write_text(
                        self._strip_overlay_block(path.read_text(encoding="utf-8")),
                        encoding="utf-8",
                    )
        if not dry_run:
            self.state["overlays"] = []

        codex_skills = self.state.get("codex_skills")
        if codex_skills:
            path = Path(codex_skills)
            if self._is_allowed_state_file(path, allowed_codex, "codex_skills"):
                if dry_run:
                    print(f"[dry-run] strip codex skills block in {codex_skills}")
                else:
                    path.write_text(
                        self._strip_codex_skills_block(
                            path.read_text(encoding="utf-8")
                        ),
                        encoding="utf-8",
                    )
        if not dry_run:
            self.state["codex_skills"] = None
            self.save_state()
            print("[ok] remove complete")
        else:
            print("[dry-run] remove preview complete")
        return 0
