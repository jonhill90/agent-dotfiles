"""Pure-stdlib SHA-pinned git source fetcher and canonical skill sync.

Fetches each pinned repository declared in `sources.json` into
`~/.agent-dotfiles/sources/<name>`, verifies the checked-out commit matches the
declared 40-character SHA (fail-closed), copies rostered skills into the
canonical `~/.agents/skills/` directory, and creates per-harness symlinks in
`~/.claude/skills/`, `~/.codex/skills/`, `~/.gemini/config/skills/`, and
`~/.hermes/skills/`.

Foreign/external skills (entries neither in the active roster nor tracked in
`state.json`) are strictly preserved and never modified or removed.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from sync_constants import HARNESS_SKILL_DIRS, PROFILES, SHA_RE
from sync_skills import (
    declared_skill_source_pins,
    load_default_skills,
    load_sources_manifest,
    roster_union,
)
from sync_util import _description_of


def read_git_head(repo_dir: Path) -> str | None:
    """Read the checked-out 40-char commit SHA from a git repo without spawning git."""
    git_dir = repo_dir / ".git"
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        return None
    raw = head_file.read_text(encoding="utf-8").strip()
    if SHA_RE.fullmatch(raw.lower()):
        return raw.lower()
    if raw.startswith("ref: "):
        ref_name = raw[5:].strip()
        ref_file = git_dir / ref_name
        if ref_file.is_file():
            val = ref_file.read_text(encoding="utf-8").strip().lower()
            return val if SHA_RE.fullmatch(val) else None
        packed = git_dir / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.startswith("#") or " " not in line:
                    continue
                sha, _, name = line.partition(" ")
                if name.strip() == ref_name and SHA_RE.fullmatch(sha.lower()):
                    return sha.lower()
    return None


class SourcesMixin:
    def sources_cache_dir(self) -> Path:
        return self.home / ".agent-dotfiles" / "sources"

    def pinned_skill_sources(self) -> list[dict[str, str]]:
        """Resolved commit info for each cached source declared in `sources.json`."""
        sources: list[dict[str, str]] = []
        cache_root = self.sources_cache_dir()
        for entry in load_sources_manifest(self.repo):
            name = entry["name"]
            if not name:
                continue
            resolved = read_git_head(cache_root / name)
            if resolved:
                sources.append(
                    {
                        "name": name,
                        "repo_url": entry["git"],
                        "resolved_commit": resolved,
                    }
                )
        return sources

    def stale_skill_source_pins(self) -> dict[str, tuple[str, str]]:
        """Source name -> (declared_ref, resolved_commit) when cache != sources.json."""
        declared = declared_skill_source_pins(self.repo)
        if not declared:
            return {}
        stale: dict[str, tuple[str, str]] = {}
        for source in self.pinned_skill_sources():
            name = source["name"]
            if name in declared and source["resolved_commit"] != declared[name].lower():
                stale[name] = (declared[name], source["resolved_commit"])
        return stale

    def fetch_sources(self, dry_run: bool = False) -> tuple[bool, list[str]]:
        """Fetch and verify all SHA-pinned skill sources from `sources.json`."""
        entries = load_sources_manifest(self.repo)
        if not entries:
            return True, []

        errors: list[str] = []
        cache_root = self.sources_cache_dir()

        for entry in entries:
            name = entry["name"]
            git_url = entry["git"]
            ref = entry["ref"].lower()
            if not name or not git_url or not SHA_RE.fullmatch(ref):
                errors.append(
                    f"invalid source declaration {name or '(unnamed)'}: "
                    f"ref must be a 40-char commit SHA (got {ref or '(missing)'})"
                )
                continue

            cache_dir = cache_root / name
            current = read_git_head(cache_dir)
            if current == ref:
                continue

            if dry_run:
                print(f"[dry-run] fetch {name}: {git_url}@{ref[:8]} -> {cache_dir}")
                continue

            cache_root.mkdir(parents=True, exist_ok=True)
            if not (cache_dir / ".git").is_dir():
                if cache_dir.exists():
                    shutil.rmtree(cache_dir)
                cache_dir.mkdir(parents=True, exist_ok=True)
                init_res = self.runner(["git", "init", "-q", str(cache_dir)], check=False)
                if init_res.returncode != 0:
                    errors.append(f"git init failed for {name}")
                    continue
                add_res = self.runner(
                    ["git", "-C", str(cache_dir), "remote", "add", "origin", git_url],
                    check=False,
                )
                if add_res.returncode != 0:
                    errors.append(f"git remote add failed for {name}")
                    continue
            else:
                set_res = self.runner(
                    ["git", "-C", str(cache_dir), "remote", "set-url", "origin", git_url],
                    check=False,
                )
                if set_res.returncode != 0:
                    errors.append(f"git remote set-url failed for {name}")
                    continue

            fetch_res = self.runner(
                ["git", "-C", str(cache_dir), "fetch", "--depth", "1", "origin", ref],
                check=False,
            )
            if fetch_res.returncode != 0:
                fetch_res = self.runner(
                    ["git", "-C", str(cache_dir), "fetch", "origin"],
                    check=False,
                )
            if fetch_res.returncode != 0:
                errors.append(f"git fetch failed for {name} ({git_url})")
                continue

            checkout_res = self.runner(
                ["git", "-C", str(cache_dir), "checkout", "--force", "--detach", ref],
                check=False,
            )
            if checkout_res.returncode != 0:
                errors.append(f"git checkout failed for {name}@{ref[:8]}")
                continue

            actual = read_git_head(cache_dir)
            if actual != ref:
                errors.append(
                    f"{name} resolved to {actual or '(unknown)'}; expected {ref}"
                )

        return not errors, errors

    def _locate_cached_skill(self, name: str) -> Path | None:
        cache_root = self.sources_cache_dir()
        for entry in load_sources_manifest(self.repo):
            source_name = entry["name"]
            if not source_name:
                continue
            candidate = cache_root / source_name / entry["skills_path"] / name
            if (candidate / "SKILL.md").is_file():
                return candidate
        return None

    def _copy_skill_atomic(self, src: Path, dst: Path) -> None:
        """Atomically stage and swap a skill directory inside its parent."""
        parent = dst.parent
        parent.mkdir(parents=True, exist_ok=True)
        stage = parent / f".{dst.name}.staging-{os.getpid()}"
        backup = parent / f".{dst.name}.old-{os.getpid()}"
        if stage.exists():
            shutil.rmtree(stage)
        if backup.exists():
            shutil.rmtree(backup)
        shutil.copytree(src, stage)
        moved_old = False
        try:
            if dst.is_symlink():
                dst.unlink()
            elif dst.exists():
                dst.rename(backup)
                moved_old = True
            stage.rename(dst)
        except Exception:
            if stage.exists():
                shutil.rmtree(stage)
            if moved_old and backup.exists() and not dst.exists():
                backup.rename(dst)
            raise
        finally:
            if backup.exists():
                shutil.rmtree(backup)

    def sync_canonical_skills(self, dry_run: bool = False) -> tuple[bool, list[str]]:
        """Sync rostered skills from cached sources into `~/.agents/skills/`.

        Foreign/external skills (not in the active roster and not tracked in
        `state["managed_skills"]`) are never touched or deleted.
        """
        wanted = roster_union(self.repo)
        canonical_root = self.home / ".agents" / "skills"
        managed = set(self.state.get("managed_skills", []))
        legacy_neutral = set(self.state.get("neutral_skills", []))
        owned = managed | legacy_neutral

        if not dry_run:
            canonical_root.mkdir(parents=True, exist_ok=True)

        missing: list[str] = []
        resolved_sources: dict[str, Path] = {}
        for name in wanted:
            src = self._locate_cached_skill(name)
            if src is None:
                missing.append(name)
            else:
                resolved_sources[name] = src

        if missing and not dry_run:
            return False, missing

        if dry_run:
            for name in wanted:
                dst = canonical_root / name
                if name in resolved_sources:
                    action = "update" if dst.exists() else "install"
                    print(f"[dry-run] {action} canonical skill: {dst}")
                else:
                    print(f"[dry-run] install canonical skill (after fetch): {dst}")
            for name in sorted(owned - set(wanted)):
                dst = canonical_root / name
                if dst.exists() or dst.is_symlink():
                    print(f"[dry-run] remove retired managed skill: {dst}")
            return True, []

        claude_skills = (self.home / ".claude" / "skills").resolve(strict=False)
        for name in wanted:
            src = resolved_sources[name]
            dst = canonical_root / name
            if dst.is_symlink():
                target_resolved = dst.resolve(strict=False)
                is_legacy_claude_link = target_resolved.parent == claude_skills
                if name not in owned and not is_legacy_claude_link:
                    print(f"[skip] foreign skill symlink preserved: {dst}")
                    continue
            elif dst.exists() and name not in owned:
                if _description_of(dst / "SKILL.md") != _description_of(src / "SKILL.md"):
                    print(f"[skip] unmanaged skill preserved: {dst}")
                    continue
            self._copy_skill_atomic(src, dst)
            managed.add(name)

        for name in sorted(owned - set(wanted)):
            dst = canonical_root / name
            if dst.is_symlink():
                dst.unlink()
            elif dst.is_dir():
                shutil.rmtree(dst)
            managed.discard(name)

        self.state["managed_skills"] = sorted(managed)
        self.state.pop("neutral_skills", None)
        return True, []

    def sync_harness_skill_links(
        self, profile: str | None = None, dry_run: bool = False
    ) -> dict[str, list[str]]:
        """Symlink canonical `~/.agents/skills/<skill>` into each profile
        harness's skills directory, strictly preserving foreign skills."""
        active_profile = profile or self.profile
        harnesses = PROFILES[active_profile]["skill_link_harnesses"]
        canonical_root = self.home / ".agents" / "skills"
        state_links = self.state.setdefault("harness_skill_links", {})
        linked_report: dict[str, list[str]] = {}

        for harness in harnesses:
            rel_dir = HARNESS_SKILL_DIRS[harness]
            target_dir = self.home / rel_dir
            wanted = set(load_default_skills(self.repo, harness))
            managed = set(state_links.get(harness, []))

            if not dry_run:
                target_dir.mkdir(parents=True, exist_ok=True)

            active: list[str] = []
            for name in sorted(wanted):
                canonical = canonical_root / name
                link_path = target_dir / name

                if not dry_run and not canonical.exists():
                    continue

                if link_path.is_symlink():
                    if link_path.resolve(strict=False) == canonical.resolve(strict=False):
                        managed.add(name)
                        active.append(name)
                    elif name in managed:
                        if dry_run:
                            print(f"[dry-run] relink {link_path} -> {canonical}")
                        else:
                            link_path.unlink()
                            link_path.symlink_to(canonical)
                        active.append(name)
                    else:
                        print(f"[skip] foreign skill symlink preserved: {link_path}")
                elif link_path.exists():
                    print(f"[skip] existing unmanaged skill preserved: {link_path}")
                else:
                    if dry_run:
                        print(f"[dry-run] link {link_path} -> {canonical}")
                    else:
                        link_path.symlink_to(canonical)
                        managed.add(name)
                    active.append(name)

            for name in sorted(managed - wanted):
                link_path = target_dir / name
                if link_path.is_symlink():
                    if dry_run:
                        print(f"[dry-run] unlink retired skill: {link_path}")
                    else:
                        link_path.unlink()
                if not dry_run:
                    managed.discard(name)

            if not dry_run:
                state_links[harness] = sorted(managed)
            linked_report[harness] = active

        return linked_report

    def remove_managed_skills(self, dry_run: bool = False) -> None:
        """Remove ONLY managed harness symlinks and canonical managed skills."""
        state_links = self.state.get("harness_skill_links", {})
        for harness, names in list(state_links.items()):
            rel_dir = HARNESS_SKILL_DIRS.get(harness)
            if not rel_dir:
                continue
            target_dir = self.home / rel_dir
            for name in names:
                link_path = target_dir / name
                if link_path.is_symlink():
                    if dry_run:
                        print(f"[dry-run] unlink {link_path}")
                    else:
                        link_path.unlink()
        if not dry_run:
            self.state["harness_skill_links"] = {}

        canonical_root = self.home / ".agents" / "skills"
        for name in list(self.state.get("managed_skills", [])):
            dst = canonical_root / name
            if dst.is_symlink():
                if dry_run:
                    print(f"[dry-run] remove {dst}")
                else:
                    dst.unlink()
            elif dst.is_dir():
                if dry_run:
                    print(f"[dry-run] remove {dst}")
                else:
                    shutil.rmtree(dst)
        if not dry_run:
            self.state["managed_skills"] = []
