"""End-to-end tests for native SHA-pinned source fetch, canonical skill sync,
foreign skill preservation, dry-run safety, and mac/jumpbox profiles."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SyncTestCase, make_git_skill_source  # noqa: E402

FOREIGN_SKILLS = (
    "rex",
    "herdr",
    "t3-code",
    "orca-cli",
    "orchestration",
    "remote-agent-harnesses",
    "cua-driver",
    "prompt-context-compiler",
)


class NativeSourceSyncTests(SyncTestCase):
    def _configure_local_source(
        self, skills: dict[str, str] | None = None
    ) -> tuple[Path, str]:
        src_repo, sha = make_git_skill_source(
            self.root,
            skills
            or {
                "github-cli": "GitHub CLI workflows.",
                "memory-conventions": "Durable memory rules.",
            },
        )
        manifest = {
            "version": 1,
            "sources": [
                {
                    "name": "skills-public",
                    "git": str(src_repo),
                    "ref": sha,
                    "skills_path": "skills",
                }
            ],
        }
        (self.repo / "sources.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        return src_repo, sha

    def test_fetches_pinned_sha_and_symlinks_all_four_harnesses(self) -> None:
        _, sha = self._configure_local_source()

        rc = self.syncer.apply()
        self.assertEqual(rc, 0)

        cache_dir = self.home / ".agent-dotfiles" / "sources" / "skills-public"
        self.assertEqual(sync.read_git_head(cache_dir), sha)

        for skill in ("github-cli", "memory-conventions"):
            canonical = self.home / ".agents" / "skills" / skill
            self.assertTrue((canonical / "SKILL.md").is_file())
            for rel_dir in sync.HARNESS_SKILL_DIRS.values():
                link = self.home / rel_dir / skill
                self.assertTrue(link.is_symlink(), f"{link} must be a symlink")
                self.assertEqual(link.resolve(), canonical.resolve())

        for rel_root in (
            Path(".claude/CLAUDE.md"),
            Path(".codex/AGENTS.md"),
            Path(".gemini/GEMINI.md"),
            Path(".hermes/AGENTS.md"),
        ):
            root_file = self.home / rel_root
            self.assertTrue(root_file.is_file(), f"{root_file} missing")
            text = root_file.read_text(encoding="utf-8")
            self.assertIn(sync.SYNC_MARKER, text)
            self.assertIn("core rules", text)

        self.assertEqual(self.syncer.status(), 0)
        self.assertEqual(self.syncer.doctor(env={}), 0)

    def test_strictly_preserves_foreign_skills_across_apply_doctor_and_remove(
        self,
    ) -> None:
        self._configure_local_source()

        # Plant foreign skills in ~/.agents/skills and every harness skills dir.
        planted: list[Path] = []
        all_skill_dirs = [Path(".agents/skills"), *sync.HARNESS_SKILL_DIRS.values()]
        for rel_dir in all_skill_dirs:
            for foreign in FOREIGN_SKILLS:
                f_dir = self.home / rel_dir / foreign
                f_dir.mkdir(parents=True, exist_ok=True)
                marker = f_dir / "SKILL.md"
                marker.write_text(f"foreign:{foreign}\n", encoding="utf-8")
                planted.append(marker)

        self.assertEqual(self.syncer.apply(), 0)
        self.assertEqual(self.syncer.doctor(env={}), 0)
        self.assertEqual(self.syncer.status(), 0)

        for marker in planted:
            self.assertTrue(marker.is_file(), f"foreign skill lost on apply: {marker}")

        # Retire a managed skill from roster -> managed skill removed, foreign intact.
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n", encoding="utf-8"
        )
        self.assertEqual(self.syncer.apply(), 0)
        self.assertFalse((self.home / ".agents" / "skills" / "memory-conventions").exists())
        self.assertFalse((self.home / ".claude" / "skills" / "memory-conventions").exists())
        for marker in planted:
            self.assertTrue(marker.is_file(), f"foreign skill lost on prune: {marker}")

        # Full remove -> managed links & skills removed, foreign 100% intact.
        self.assertEqual(self.syncer.remove(), 0)
        self.assertFalse((self.home / ".agents" / "skills" / "github-cli").exists())
        self.assertFalse((self.home / ".gemini" / "config" / "skills" / "github-cli").exists())
        for marker in planted:
            self.assertTrue(marker.is_file(), f"foreign skill lost on remove: {marker}")

    def test_dry_run_makes_zero_mutations_to_home(self) -> None:
        self._configure_local_source()

        rc = self.syncer.apply(dry_run=True)
        self.assertEqual(rc, 0)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_preserves_hand_authored_antigravity_and_hermes_roots(self) -> None:
        self._configure_local_source()
        gemini_root = self.home / ".gemini" / "GEMINI.md"
        gemini_root.parent.mkdir(parents=True)
        gemini_root.write_text("# My custom Antigravity rules\n", encoding="utf-8")

        agy_cli = self.home / ".gemini" / "antigravity-cli" / "AGENTS.md"
        agy_cli.parent.mkdir(parents=True)
        agy_cli.write_text("# My custom agy-cli rules\n", encoding="utf-8")

        hermes_root = self.home / ".hermes" / "AGENTS.md"
        hermes_root.parent.mkdir(parents=True)
        hermes_root.write_text("# My custom Hermes rules\n", encoding="utf-8")

        self.assertEqual(self.syncer.apply(), 0)
        self.assertEqual(gemini_root.read_text(), "# My custom Antigravity rules\n")
        self.assertEqual(agy_cli.read_text(), "# My custom agy-cli rules\n")
        self.assertEqual(hermes_root.read_text(), "# My custom Hermes rules\n")
        self.assertEqual(self.syncer.status(), 0)
        self.assertEqual(self.syncer.doctor(env={}), 0)

        # remove() must also leave hand-authored roots untouched.
        self.assertEqual(self.syncer.remove(), 0)
        self.assertEqual(gemini_root.read_text(), "# My custom Antigravity rules\n")
        self.assertEqual(agy_cli.read_text(), "# My custom agy-cli rules\n")
        self.assertEqual(hermes_root.read_text(), "# My custom Hermes rules\n")

    def test_fails_closed_on_non_sha_ref_in_sources_json(self) -> None:
        (self.repo / "sources.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "sources": [
                        {
                            "name": "skills-public",
                            "git": "https://github.com/jonhill90/skills.git",
                            "ref": "main",
                            "skills_path": "skills",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        self.assertNotEqual(self.syncer.apply(), 0)
        self.assertFalse(self.syncer.state_file.exists())

    def test_jumpbox_profile_omits_gui_claude_plugins_while_mac_keeps_them(
        self,
    ) -> None:
        (self.repo / "settings" / "claude" / "settings.json").write_text(
            json.dumps(
                {
                    "enabledPlugins": {
                        "playwright@claude-plugins-official": True,
                        "other@official": True,
                    },
                    "alwaysThinkingEnabled": True,
                }
            ),
            encoding="utf-8",
        )

        jumpbox = sync.Sync(repo_root=self.repo, home=self.home, profile="jumpbox")
        jumpbox.merge_settings("claude", self.home / ".claude" / "settings.json")
        jb_live = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertNotIn(
            "playwright@claude-plugins-official", jb_live.get("enabledPlugins", {})
        )
        self.assertEqual(jb_live["enabledPlugins"], {"other@official": True})

        mac_home = self.root / "mac-home"
        mac_home.mkdir()
        mac = sync.Sync(repo_root=self.repo, home=mac_home, profile="mac")
        mac.merge_settings("claude", mac_home / ".claude" / "settings.json")
        mac_live = json.loads((mac_home / ".claude" / "settings.json").read_text())
        self.assertTrue(
            mac_live["enabledPlugins"]["playwright@claude-plugins-official"]
        )
