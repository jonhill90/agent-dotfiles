"""Pi root-file projection."""

from __future__ import annotations

import shutil
from pathlib import Path

from sync_util import is_sync_managed


class PiMixin:
    def pi_available(self) -> bool:
        return shutil.which("pi") is not None

    def project_pi(self, dry_run: bool = False) -> Path | None:
        pi_dir = self.home / ".pi" / "agent"
        if not pi_dir.is_dir():
            if self.pi_available():
                if not dry_run:
                    pi_dir.mkdir(parents=True, exist_ok=True)
            else:
                return None
        target = pi_dir / "AGENTS.md"
        if target.exists() and not is_sync_managed(target.read_text(encoding="utf-8")):
            print(f"[skip] hand-authored, not overwriting: {target}")
            return None

        rendered = self.render_root_file("pi")
        if dry_run:
            print(f"[dry-run] write {target}")
            return target
        target.write_text(rendered, encoding="utf-8")
        self.state["pi_agents_md"] = str(target)
        return target
