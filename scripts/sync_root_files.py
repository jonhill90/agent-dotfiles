"""Native instruction compilation, overlays, teardown, and drift detection."""

from __future__ import annotations

import re
from pathlib import Path

from sync_constants import (
    HARNESS_ROOT_FILES,
    OVERLAY_BEGIN,
    OVERLAY_END,
    PROFILES,
    SYNC_MARKER,
    UNUSED_ROOT_FILES,
)
from sync_util import is_sync_managed, overlay_body, strip_frontmatter


class RootFilesMixin:
    # -- native instruction compiler -----------------------------------------

    def render_root_file(self, harness: str) -> str:
        """Render canonical global instructions plus any per-harness overlay."""
        core = strip_frontmatter(
            (self.repo / "instructions" / "global.instructions.md").read_text(
                encoding="utf-8"
            )
        ).strip()
        body = overlay_body(self.repo, harness)
        if body:
            return (
                f"{SYNC_MARKER}\n\n{core}\n\n"
                f"{OVERLAY_BEGIN}\n\n{body}\n\n{OVERLAY_END}\n"
            )
        return f"{SYNC_MARKER}\n\n{core}\n"

    def compile_root_files(
        self, profile: str | None = None, dry_run: bool = False
    ) -> list[Path]:
        """Compile global instructions + overlay into each installed harness's
        root file without overwriting hand-authored files (files lacking
        SYNC_MARKER)."""
        active_profile = profile or self.profile
        profile_cfg = PROFILES[active_profile]
        candidate_harnesses = tuple(profile_cfg["harnesses"]) + tuple(
            profile_cfg["optional_harnesses"]
        )
        written: list[Path] = []
        tracked = set(self.state.get("root_files", []))

        for harness in candidate_harnesses:
            rels = HARNESS_ROOT_FILES.get(harness)
            if not rels:
                continue
            rendered = self.render_root_file(harness)
            for index, rel in enumerate(rels):
                root = self.home / rel
                parent_exists = root.parent.is_dir()
                will_exist_in_profile = (
                    dry_run and harness in profile_cfg["harnesses"] and index == 0
                )
                if not parent_exists and not will_exist_in_profile:
                    continue
                if root.is_file():
                    existing = root.read_text(encoding="utf-8")
                    if not is_sync_managed(existing):
                        print(f"[skip] hand-authored, not overwriting: {root}")
                        continue
                    if existing == rendered:
                        tracked.add(str(root))
                        continue
                if dry_run:
                    print(f"[dry-run] compile {root}")
                else:
                    root.write_text(rendered, encoding="utf-8")
                    tracked.add(str(root))
                written.append(root)

        if not dry_run:
            self.state["root_files"] = sorted(tracked)
        return written

    # -- teardown -----------------------------------------------------------

    def teardown_unused_root_files(self, dry_run: bool = False) -> list[Path]:
        removed: list[Path] = []
        for relative in UNUSED_ROOT_FILES:
            path = self.home / relative
            if path.is_file() and is_sync_managed(path.read_text(encoding="utf-8")):
                if dry_run:
                    print(f"[dry-run] remove unused root file: {path}")
                else:
                    path.unlink()
                removed.append(path)
        if not dry_run:
            self.state["removed"] = sorted(
                set(self.state.get("removed", [])) | {str(p) for p in removed}
            )
        return removed

    # -- instruction overlays -------------------------------------------------

    @staticmethod
    def _strip_overlay_block(text: str) -> str:
        pattern = re.compile(
            r"\n*" + re.escape(OVERLAY_BEGIN) + r".*?" + re.escape(OVERLAY_END) + r"\n?",
            re.S,
        )
        return pattern.sub("", text)

    @staticmethod
    def _deployed_overlay_body(text: str) -> str:
        match = re.search(
            re.escape(OVERLAY_BEGIN) + r"\n\n(.*?)\n\n" + re.escape(OVERLAY_END),
            text,
            re.S,
        )
        return match.group(1) if match else ""

    def instructions_drift(self) -> list[str]:
        """Deployed managed root files whose content disagrees with the repo.

        Hand-authored files without SYNC_MARKER (unless they carry a managed
        overlay block) are skipped so user-owned rules never trigger false
        drift alarms.
        """
        drifted: list[str] = []
        for harness, rels in HARNESS_ROOT_FILES.items():
            expected_full = self.render_root_file(harness)
            expected_overlay = overlay_body(self.repo, harness)
            for rel in rels:
                path = self.home / rel
                if not path.is_file():
                    continue
                text = path.read_text(encoding="utf-8")
                if is_sync_managed(text):
                    if text != expected_full:
                        drifted.append(str(path))
                elif OVERLAY_BEGIN in text:
                    if self._deployed_overlay_body(text) != expected_overlay:
                        drifted.append(str(path))
        pi_path = self.home / ".pi" / "agent" / "AGENTS.md"
        if pi_path.is_file():
            text = pi_path.read_text(encoding="utf-8")
            if is_sync_managed(text):
                if text != self.render_root_file("pi"):
                    drifted.append(str(pi_path))
        return sorted(drifted)

    def apply_overlays(self, dry_run: bool = False) -> list[Path]:
        """Append or refresh each harness's overlay block on its root file."""
        written: list[Path] = []
        for harness, rels in HARNESS_ROOT_FILES.items():
            for rel in rels:
                root = self.home / rel
                if not root.is_file():
                    continue
                text = root.read_text(encoding="utf-8")
                base = self._strip_overlay_block(text)
                body = overlay_body(self.repo, harness)
                if body:
                    new = (
                        base.rstrip("\n")
                        + "\n\n"
                        + OVERLAY_BEGIN
                        + "\n\n"
                        + body
                        + "\n\n"
                        + OVERLAY_END
                        + "\n"
                    )
                    written.append(root)
                else:
                    new = base
                if new != text:
                    if dry_run:
                        print(f"[dry-run] update overlay in {root}")
                    else:
                        root.write_text(new, encoding="utf-8")
        if not dry_run:
            self.state["overlays"] = [str(p) for p in written]
        return written
