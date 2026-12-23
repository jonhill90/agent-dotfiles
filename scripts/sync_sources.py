"""Pure-stdlib SHA-pinned git source fetcher and canonical skill sync.

Fetches each pinned repository declared in `sources.json` into
`~/.agent-dotfiles/sources/<name>`, verifies via git that HEAD resolves to the
exact declared 40-character commit SHA and that the working tree is completely
clean (fail-closed against tampered or dirty caches), copies rostered skills
into `~/.agents/skills/` with path-containment and symlink-escape guards, and
creates per-harness symlinks in `~/.claude/skills/`, `~/.codex/skills/`,
`~/.gemini/config/skills/`, and `~/.hermes/skills/`.

Foreign/external skills and user-retargeted symlinks are strictly preserved and
never overwritten or deleted.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from sync_constants import HARNESS_SKILL_DIRS, PROFILES, SHA_RE
from sync_skills import (
    declared_skill_source_pins,
    load_default_skills,
    load_sources_manifest,
    roster_union,
)
from sync_util import (
    ensure_within,
    no_symlink_components_under,
    validate_relative_subpath,
    validate_safe_name,
)


def read_git_head(repo_dir: Path) -> str | None:
    """Read the checked-out 40-char commit SHA from `.git/HEAD` (read-only helper
    used for offline status/doctor reporting; apply verifies with real git)."""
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


def _validate_skill_tree_symlinks(src_root: Path) -> None:
    """Reject any symlink inside a skill source tree that escapes `src_root`."""
    resolved_root = src_root.resolve()
    for dirpath, dirnames, filenames in os.walk(src_root, followlinks=False):
        current = Path(dirpath)
        for entry_name in [*dirnames, *filenames]:
            entry = current / entry_name
            if not entry.is_symlink():
                continue
            target = entry.resolve(strict=False)
            if not target.is_relative_to(resolved_root):
                raise ValueError(
                    f"unsafe symlink inside skill source {src_root}: "
                    f"{entry} -> {target} escapes skill directory"
                )


def _raw_link_matches_path(
    link_path: Path, expected_parent: Path, name: str, home: Path
) -> bool:
    """True iff `link_path` is a symlink whose direct os.readlink() target
    has no '..' traversal segments (preventing normpath collapse across
    intermediate symlinks), matches `expected_parent / name` directly, AND
    whose real resolved path equals `home.resolve() / rel_parent / name`
    with zero symlink components under `home`."""
    if not link_path.is_symlink():
        return False
    if not no_symlink_components_under(home, expected_parent):
        return False
    raw_target = Path(os.readlink(link_path))
    if not raw_target.is_absolute():
        return False
    if ".." in raw_target.parts or "." in raw_target.parts:
        return False
    home_resolved = home.resolve(strict=False)
    try:
        rel_parent = expected_parent.relative_to(home)
    except ValueError:
        try:
            rel_parent = expected_parent.relative_to(home_resolved)
        except ValueError:
            return False
    expected_resolved = home_resolved / rel_parent / name
    expected_variants = {home / rel_parent / name, expected_resolved}
    if raw_target not in expected_variants:
        return False
    return link_path.resolve(strict=False) == expected_resolved


class SourcesMixin:
    def sources_cache_dir(self) -> Path:
        return self.home / ".agent-dotfiles" / "sources"

    def _run_git_capture(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """Run git isolated to `self.home` with captured stdout/stderr."""
        env = {**os.environ, "HOME": str(self.home)}
        return subprocess.run(
            ["git", *args],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )

    def _verify_clean_checkout(self, cache_dir: Path, expected_ref: str) -> tuple[bool, str]:
        """Verify via git that `cache_dir` has a real commit object matching
        `expected_ref` and a completely clean working tree (zero modified or
        untracked files)."""
        if not (cache_dir / ".git").is_dir():
            return False, "cache directory is not a git repository"
        rev = self._run_git_capture(
            ["-C", str(cache_dir), "rev-parse", "--verify", "HEAD^{commit}"]
        )
        if rev.returncode != 0:
            return False, f"git rev-parse HEAD failed: {rev.stderr.strip()}"
        actual = rev.stdout.strip().lower()
        if actual != expected_ref.lower():
            return (
                False,
                f"HEAD is {actual or '(unknown)'}; expected {expected_ref.lower()}",
            )
        status = self._run_git_capture(
            [
                "-C",
                str(cache_dir),
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--ignored=matching",
            ]
        )
        if status.returncode != 0:
            return False, f"git status failed: {status.stderr.strip()}"
        if status.stdout.strip():
            return (
                False,
                "cached checkout is dirty or has untracked/ignored files; "
                f"remove {cache_dir} and re-run apply",
            )
        return True, actual

    def pinned_skill_sources(self) -> list[dict[str, str]]:
        """Resolved commit info for each cached source declared in `sources.json`."""
        sources: list[dict[str, str]] = []
        cache_root = self.sources_cache_dir()
        for entry in load_sources_manifest(self.repo):
            name = entry["name"]
            if not name:
                continue
            cache_dir = ensure_within(cache_root, cache_root / name, label="source cache")
            resolved = read_git_head(cache_dir)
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
        """Fetch and cryptographically verify all SHA-pinned skill sources."""
        try:
            entries = load_sources_manifest(self.repo)
        except ValueError as exc:
            return False, [f"invalid sources.json: {exc}"]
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
            try:
                validate_safe_name(name, label="source name")
                validate_relative_subpath(entry["skills_path"], label="skills_path")
                cache_dir = ensure_within(cache_root, cache_root / name, label="source cache")
            except ValueError as exc:
                errors.append(str(exc))
                continue

            if (cache_dir / ".git").is_dir():
                clean_ok, clean_detail = self._verify_clean_checkout(cache_dir, ref)
                if clean_ok:
                    continue
                if "dirty or has untracked" in clean_detail:
                    errors.append(f"{name}: {clean_detail}")
                    continue

            if dry_run:
                print(f"[dry-run] fetch {name}: {git_url}@{ref[:8]} -> {cache_dir}")
                continue

            cache_root.mkdir(parents=True, exist_ok=True)
            if not (cache_dir / ".git").is_dir():
                if cache_dir.exists() or cache_dir.is_symlink():
                    if cache_dir.is_symlink():
                        cache_dir.unlink()
                    else:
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

            clean_res = self.runner(
                ["git", "-C", str(cache_dir), "clean", "-fdx"],
                check=False,
            )
            if clean_res.returncode != 0:
                errors.append(f"git clean failed for {name}")
                continue

            verified, detail = self._verify_clean_checkout(cache_dir, ref)
            if not verified:
                errors.append(f"{name}: verification failed ({detail})")

        return not errors, errors

    def _locate_cached_skill(
        self, name: str, verify_clean: bool = False
    ) -> tuple[Path | None, str | None]:
        validate_safe_name(name, label="skill name")
        cache_root = self.sources_cache_dir()
        for entry in load_sources_manifest(self.repo):
            source_name = entry["name"]
            if not source_name:
                continue
            cache_dir = ensure_within(
                cache_root, cache_root / source_name, label="source cache"
            )
            skills_root = ensure_within(
                cache_dir,
                cache_dir / validate_relative_subpath(entry["skills_path"], label="skills_path"),
                label="skills_path",
            )
            candidate = ensure_within(skills_root, skills_root / name, label="skill path")
            if (candidate / "SKILL.md").is_file():
                if verify_clean:
                    ok, detail = self._verify_clean_checkout(cache_dir, entry["ref"])
                    if not ok:
                        return None, f"{source_name}: {detail}"
                return candidate, None
        return None, None

    def _copy_skill_atomic(self, src: Path, dst: Path) -> None:
        """Atomically stage and swap a skill directory inside its parent.

        Rejects escaping symlinks inside `src`, copies with `symlinks=True`
        (never dereferencing external targets), and only removes `backup` after
        the swap succeeds so a failed restore never loses last-known-good data.
        """
        _validate_skill_tree_symlinks(src)
        parent = dst.parent
        parent.mkdir(parents=True, exist_ok=True)
        stage = parent / f".{dst.name}.staging-{os.getpid()}"
        backup = parent / f".{dst.name}.old-{os.getpid()}"
        if stage.exists():
            shutil.rmtree(stage)
        if backup.exists():
            shutil.rmtree(backup)
        shutil.copytree(src, stage, symlinks=True)
        moved_old = False
        swapped = False
        try:
            if dst.is_symlink():
                dst.unlink()
            elif dst.exists():
                dst.rename(backup)
                moved_old = True
            stage.rename(dst)
            swapped = True
        except Exception:
            if stage.exists():
                shutil.rmtree(stage)
            if moved_old and backup.exists() and not dst.exists():
                backup.rename(dst)
            raise
        finally:
            if swapped and backup.exists():
                shutil.rmtree(backup)

    def _validated_state_names(self, raw_names: list[str], label: str) -> set[str]:
        """Validate persisted state names before any filesystem operation."""
        valid: set[str] = set()
        for raw in raw_names:
            try:
                valid.add(validate_safe_name(raw, label=label))
            except ValueError as exc:
                print(f"[warn] ignoring unsafe state entry: {exc}")
        return valid

    def sync_canonical_skills(self, dry_run: bool = False) -> tuple[bool, list[str]]:
        """Sync rostered skills from verified cached sources into `~/.agents/skills/`.

        Ownership is strictly explicit (tracked in `state["managed_skills"]`).
        Any pre-existing unowned skill directory or symlink is preserved
        untouched regardless of description content.
        """
        wanted = roster_union(self.repo)
        canonical_root = self.home / ".agents" / "skills"
        managed = self._validated_state_names(
            self.state.get("managed_skills", []), label="managed skill"
        )
        legacy_neutral = (
            self._validated_state_names(
                self.state.get("neutral_skills", []), label="legacy skill"
            )
            - managed
        )
        claude_skills = self.home / ".claude" / "skills"

        def is_exact_legacy_symlink(path: Path, skill_name: str) -> bool:
            if not _raw_link_matches_path(path, claude_skills, skill_name, self.home):
                return False
            return not (claude_skills / skill_name).is_symlink()

        if not no_symlink_components_under(self.home, canonical_root):
            return False, [
                f"canonical skills path contains a symlink component: {canonical_root}"
            ]

        if not dry_run:
            canonical_root.mkdir(parents=True, exist_ok=True)

        missing: list[str] = []
        errors: list[str] = []
        resolved_sources: dict[str, Path] = {}
        for name in wanted:
            src, err = self._locate_cached_skill(name, verify_clean=not dry_run)
            if err:
                errors.append(err)
            elif src is None:
                missing.append(name)
            else:
                resolved_sources[name] = src

        if errors and not dry_run:
            return False, errors
        if missing and not dry_run:
            return False, missing

        if dry_run:
            for name in wanted:
                dst = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                if name in resolved_sources:
                    is_owned_existing = name in managed or (
                        name in legacy_neutral and is_exact_legacy_symlink(dst, name)
                    )
                    if (dst.exists() or dst.is_symlink()) and not is_owned_existing:
                        print(f"[skip] existing unmanaged skill preserved: {dst}")
                    else:
                        action = "update" if dst.exists() else "install"
                        print(f"[dry-run] {action} canonical skill: {dst}")
                else:
                    print(f"[dry-run] install canonical skill (after fetch): {dst}")
            for name in sorted(managed - set(wanted)):
                dst = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                if dst.exists() or dst.is_symlink():
                    print(f"[dry-run] remove retired managed skill: {dst}")
            for name in sorted(legacy_neutral - set(wanted)):
                dst = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                if is_exact_legacy_symlink(dst, name):
                    print(f"[dry-run] remove retired legacy symlink: {dst}")
            return True, []

        for name in wanted:
            src = resolved_sources[name]
            dst = ensure_within(
                canonical_root,
                canonical_root / name,
                label="canonical skill",
                follow_leaf=False,
            )
            if dst.exists() or dst.is_symlink():
                if name in managed:
                    if dst.is_symlink():
                        print(f"[skip] user-owned skill symlink preserved: {dst}")
                        managed.discard(name)
                        continue
                elif name in legacy_neutral and is_exact_legacy_symlink(dst, name):
                    pass  # exact legacy symlink owned by pre-native sync -> migrate cleanly
                else:
                    print(f"[skip] existing unmanaged skill preserved: {dst}")
                    continue
            try:
                self._copy_skill_atomic(src, dst)
            except ValueError as exc:
                return False, [str(exc)]
            managed.add(name)

        for name in sorted(managed - set(wanted)):
            dst = ensure_within(
                canonical_root,
                canonical_root / name,
                label="canonical skill",
                follow_leaf=False,
            )
            if dst.is_symlink():
                print(f"[skip] user-owned skill symlink preserved: {dst}")
            elif dst.is_dir():
                shutil.rmtree(dst)
            managed.discard(name)

        for name in sorted(legacy_neutral - set(wanted)):
            dst = ensure_within(
                canonical_root,
                canonical_root / name,
                label="canonical skill",
                follow_leaf=False,
            )
            if is_exact_legacy_symlink(dst, name):
                dst.unlink()
            elif dst.exists() or dst.is_symlink():
                print(f"[skip] user-owned replacement skill preserved: {dst}")

        self.state["managed_skills"] = sorted(managed)
        self.state.pop("neutral_skills", None)
        return True, []

    def _symlink_points_to_canonical(self, link_path: Path, canonical: Path) -> bool:
        """True iff `link_path` is a symlink whose direct os.readlink() target
        points to our canonical `~/.agents/skills/<name>` directory."""
        if not _raw_link_matches_path(
            link_path, canonical.parent, canonical.name, self.home
        ):
            return False
        return not canonical.is_symlink()

    def sync_harness_skill_links(
        self, profile: str | None = None, dry_run: bool = False
    ) -> dict[str, list[str]]:
        """Symlink canonical `~/.agents/skills/<skill>` into each profile
        harness's skills directory, strictly preserving foreign skills and
        user-retargeted symlinks."""
        active_profile = profile or self.profile
        harnesses = PROFILES[active_profile]["skill_link_harnesses"]
        canonical_root = self.home / ".agents" / "skills"
        state_links = self.state.setdefault("harness_skill_links", {})
        linked_report: dict[str, list[str]] = {}

        for harness in harnesses:
            rel_dir = HARNESS_SKILL_DIRS[harness]
            target_dir = self.home / rel_dir
            if not no_symlink_components_under(self.home, target_dir):
                print(
                    f"[warn] skipping symlinked harness skills root: {target_dir}"
                )
                linked_report[harness] = []
                continue
            wanted = set(load_default_skills(self.repo, harness))
            managed = self._validated_state_names(
                state_links.get(harness, []), label=f"{harness} skill link"
            )

            if not dry_run:
                target_dir.mkdir(parents=True, exist_ok=True)

            active: list[str] = []
            for name in sorted(wanted):
                canonical = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                link_path = ensure_within(
                    target_dir,
                    target_dir / name,
                    label=f"{harness} skill link",
                    follow_leaf=False,
                )

                if not dry_run and not canonical.exists():
                    continue

                if link_path.is_symlink():
                    if self._symlink_points_to_canonical(link_path, canonical):
                        managed.add(name)
                        active.append(name)
                    else:
                        # Whether previously managed or never managed, if the
                        # symlink currently points elsewhere it is user-owned:
                        # never overwrite or delete it.
                        print(f"[skip] foreign or user-retargeted symlink preserved: {link_path}")
                        if not dry_run:
                            managed.discard(name)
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
                canonical = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                link_path = ensure_within(
                    target_dir,
                    target_dir / name,
                    label=f"{harness} skill link",
                    follow_leaf=False,
                )
                if self._symlink_points_to_canonical(link_path, canonical):
                    if dry_run:
                        print(f"[dry-run] unlink retired skill: {link_path}")
                    else:
                        link_path.unlink()
                elif link_path.is_symlink():
                    print(
                        f"[skip] user-retargeted symlink preserved on prune: {link_path}"
                    )
                if not dry_run:
                    managed.discard(name)

            if not dry_run:
                state_links[harness] = sorted(managed)
            linked_report[harness] = active

        return linked_report

    def remove_managed_skills(self, dry_run: bool = False) -> None:
        """Remove ONLY verified managed harness symlinks (pointing to our
        canonical path) and validated managed canonical skills."""
        canonical_root = self.home / ".agents" / "skills"
        canonical_safe = no_symlink_components_under(self.home, canonical_root)
        state_links = self.state.get("harness_skill_links", {})
        for harness, raw_names in list(state_links.items()):
            rel_dir = HARNESS_SKILL_DIRS.get(harness)
            if not rel_dir:
                continue
            target_dir = self.home / rel_dir
            if not no_symlink_components_under(self.home, target_dir):
                print(f"[warn] skipping symlinked harness skills root: {target_dir}")
                continue
            for name in sorted(
                self._validated_state_names(raw_names, label=f"{harness} skill link")
            ):
                canonical = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                link_path = ensure_within(
                    target_dir,
                    target_dir / name,
                    label=f"{harness} skill link",
                    follow_leaf=False,
                )
                if self._symlink_points_to_canonical(link_path, canonical):
                    if dry_run:
                        print(f"[dry-run] unlink {link_path}")
                    else:
                        link_path.unlink()
                elif link_path.is_symlink():
                    print(f"[skip] user-retargeted symlink preserved: {link_path}")
        if not dry_run:
            self.state["harness_skill_links"] = {}

        if not canonical_safe:
            print(f"[warn] skipping symlinked canonical skills root: {canonical_root}")
        else:
            for name in sorted(
                self._validated_state_names(
                    self.state.get("managed_skills", []), label="managed skill"
                )
            ):
                dst = ensure_within(
                    canonical_root,
                    canonical_root / name,
                    label="canonical skill",
                    follow_leaf=False,
                )
                if dst.is_dir() and not dst.is_symlink():
                    if dry_run:
                        print(f"[dry-run] remove {dst}")
                    else:
                        shutil.rmtree(dst)
        if not dry_run:
            self.state["managed_skills"] = []
