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

    # -- Adversarial security & preservation regression tests ----------------

    def test_dirty_or_tampered_cached_checkout_fails_closed(self) -> None:
        _, sha = self._configure_local_source()
        self.assertEqual(self.syncer.apply(), 0)

        cache_dir = self.home / ".agent-dotfiles" / "sources" / "skills-public"
        # Tamper with tracked file in cached checkout.
        skill_md = cache_dir / "skills" / "github-cli" / "SKILL.md"
        skill_md.write_text("TAMPERED CONTENT\n", encoding="utf-8")
        self.assertNotEqual(self.syncer.apply(), 0)
        self.assertNotIn(
            "TAMPERED CONTENT",
            (self.home / ".agents" / "skills" / "github-cli" / "SKILL.md").read_text(),
        )

        # Even if tracked file is restored, an injected untracked file must fail closed.
        import subprocess

        subprocess.run(["git", "-C", str(cache_dir), "checkout", "--", "."], check=True)
        (cache_dir / "skills" / "github-cli" / "evil.sh").write_text("echo pwn\n")
        self.assertNotEqual(self.syncer.apply(), 0)
        self.assertFalse(
            (self.home / ".agents" / "skills" / "github-cli" / "evil.sh").exists()
        )

        # A forged .git/HEAD without a real git repo/object must also fail closed.
        forged_home = self.root / "forged-home"
        forged_cache = forged_home / ".agent-dotfiles" / "sources" / "skills-public"
        (forged_cache / ".git").mkdir(parents=True)
        (forged_cache / ".git" / "HEAD").write_text(f"{sha}\n", encoding="utf-8")
        (forged_cache / "skills" / "github-cli").mkdir(parents=True)
        (forged_cache / "skills" / "github-cli" / "SKILL.md").write_text("forged\n")
        forged_syncer = sync.Sync(repo_root=self.repo, home=forged_home, profile="mac")
        self.assertNotEqual(forged_syncer.apply(), 0)

    def test_rejects_path_traversal_in_sources_roster_and_state(self) -> None:
        # 1. Unsafe source name
        (self.repo / "sources.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "sources": [
                        {
                            "name": "../escape",
                            "git": "https://example.com/repo.git",
                            "ref": "dc7989df24790858f510aa98f8f6d03ca0c48435",
                            "skills_path": "skills",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        self.assertNotEqual(self.syncer.apply(), 0)

        # 2. Unsafe skills_path
        (self.repo / "sources.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "sources": [
                        {
                            "name": "skills-public",
                            "git": "https://example.com/repo.git",
                            "ref": "dc7989df24790858f510aa98f8f6d03ca0c48435",
                            "skills_path": "../../etc",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        self.assertNotEqual(self.syncer.apply(), 0)

        # 3. Unsafe skill name in roster
        (self.repo / "settings" / "default-skills.txt").write_text(
            "../victim\n", encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            sync.roster_union(self.repo)

        # 4. Tampered state.json entries cannot delete files outside managed roots
        victim_dir = self.home / "victim-dir"
        victim_dir.mkdir()
        victim_file = victim_dir / "keep.txt"
        victim_file.write_text("precious\n", encoding="utf-8")
        outside_root = self.root / "outside.md"
        outside_root.write_text(sync.SYNC_MARKER + "\noutside\n", encoding="utf-8")

        self.syncer.state["managed_skills"] = ["../../victim-dir"]
        self.syncer.state["harness_skill_links"] = {"claude": ["../../victim-dir"]}
        self.syncer.state["root_files"] = [str(outside_root)]
        self.syncer.state["pi_agents_md"] = str(outside_root)
        self.syncer.remove()

        self.assertTrue(victim_file.is_file(), "tampered state deleted victim dir")
        self.assertTrue(outside_root.is_file(), "tampered state deleted outside file")

    def test_rejects_escaping_symlink_inside_skill_source(self) -> None:
        secret = self.root / "secret.txt"
        secret.write_text("top-secret\n", encoding="utf-8")
        src_skill = self.root / "evil-skill"
        src_skill.mkdir()
        (src_skill / "SKILL.md").write_text("---\nname: evil\n---\n")
        (src_skill / "leak.txt").symlink_to(secret)

        dst = self.home / ".agents" / "skills" / "evil"
        with self.assertRaises(ValueError):
            self.syncer._copy_skill_atomic(src_skill, dst)
        self.assertFalse(dst.exists())

    def test_unowned_colliding_skill_is_never_adopted_or_overwritten(self) -> None:
        self._configure_local_source(
            {"github-cli": "GitHub CLI workflows.", "memory-conventions": "Durable memory."}
        )
        # Plant an unowned skill with an identical description AND another with empty description.
        unowned_same = self.home / ".agents" / "skills" / "github-cli"
        unowned_same.mkdir(parents=True)
        (unowned_same / "SKILL.md").write_text(
            "---\nname: github-cli\ndescription: GitHub CLI workflows.\n---\nCUSTOM BODY\n",
            encoding="utf-8",
        )
        unowned_empty = self.home / ".agents" / "skills" / "memory-conventions"
        unowned_empty.mkdir(parents=True)
        (unowned_empty / "SKILL.md").write_text("my hand-written skill\n", encoding="utf-8")

        self.assertEqual(self.syncer.apply(), 0)
        self.assertIn("CUSTOM BODY", (unowned_same / "SKILL.md").read_text())
        self.assertEqual((unowned_empty / "SKILL.md").read_text(), "my hand-written skill\n")
        self.assertEqual(self.syncer.state.get("managed_skills", []), [])

        # remove() must leave both unowned skills completely intact.
        self.assertEqual(self.syncer.remove(), 0)
        self.assertIn("CUSTOM BODY", (unowned_same / "SKILL.md").read_text())
        self.assertEqual((unowned_empty / "SKILL.md").read_text(), "my hand-written skill\n")

    def test_user_retargeted_harness_symlink_is_never_overwritten_or_unlinked(
        self,
    ) -> None:
        self._configure_local_source()
        self.assertEqual(self.syncer.apply(), 0)

        custom_target = self.root / "my-custom-github-cli"
        custom_target.mkdir()
        (custom_target / "SKILL.md").write_text("user custom\n", encoding="utf-8")

        claude_link = self.home / ".claude" / "skills" / "github-cli"
        claude_link.unlink()
        claude_link.symlink_to(custom_target)

        # Re-apply must preserve the user-retargeted symlink.
        self.assertEqual(self.syncer.apply(), 0)
        self.assertEqual(claude_link.resolve(), custom_target.resolve())

        # Retiring github-cli from roster must NOT unlink the user-retargeted symlink.
        (self.repo / "settings" / "default-skills.txt").write_text(
            "memory-conventions\n", encoding="utf-8"
        )
        self.assertEqual(self.syncer.apply(), 0)
        self.assertTrue(claude_link.is_symlink())
        self.assertEqual(claude_link.resolve(), custom_target.resolve())

        # Full remove() must also preserve the user-retargeted symlink.
        self.syncer.state.setdefault("harness_skill_links", {})["claude"] = [
            "github-cli"
        ]
        self.assertEqual(self.syncer.remove(), 0)
        self.assertTrue(claude_link.is_symlink())
        self.assertEqual(claude_link.resolve(), custom_target.resolve())

    def test_failed_atomic_restore_preserves_backup_directory(self) -> None:
        from unittest import mock

        src = self.root / "src-skill"
        src.mkdir()
        (src / "SKILL.md").write_text("new\n", encoding="utf-8")
        dst = self.home / ".agents" / "skills" / "demo"
        dst.mkdir(parents=True)
        (dst / "SKILL.md").write_text("last-known-good\n", encoding="utf-8")

        real_rename = Path.rename
        calls = {"n": 0}

        def failing_rename(path_self: Path, target: Path):
            calls["n"] += 1
            if calls["n"] == 1:
                # 1st rename: dst -> backup succeeds
                return real_rename(path_self, target)
            # 2nd rename (stage -> dst) AND 3rd rename (backup -> dst) both fail
            raise OSError("simulated disk error")

        with mock.patch.object(Path, "rename", failing_rename):
            with self.assertRaises(OSError):
                self.syncer._copy_skill_atomic(src, dst)

        backups = list((self.home / ".agents" / "skills").glob(".demo.old-*"))
        self.assertEqual(len(backups), 1, "backup must survive when restore fails")
        self.assertEqual((backups[0] / "SKILL.md").read_text(), "last-known-good\n")

    def test_hand_authored_root_quoting_sync_marker_is_preserved(self) -> None:
        self._configure_local_source()
        gemini = self.home / ".gemini" / "GEMINI.md"
        gemini.parent.mkdir(parents=True)
        quoted = f"# My Notes\n\nDo not confuse with `{sync.SYNC_MARKER}`.\n"
        gemini.write_text(quoted, encoding="utf-8")

        cursor = self.home / ".cursor" / "AGENTS.md"
        cursor.parent.mkdir(parents=True)
        cursor.write_text(quoted, encoding="utf-8")

        self.assertEqual(self.syncer.apply(), 0)
        self.assertEqual(gemini.read_text(), quoted)
        self.assertEqual(cursor.read_text(), quoted)

        self.syncer.state.setdefault("root_files", []).append(str(gemini))
        self.assertEqual(self.syncer.remove(), 0)
        self.assertEqual(gemini.read_text(), quoted)

    def test_dry_run_on_populated_home_mutates_zero_files(self) -> None:
        self._configure_local_source()
        # Populate home first with foreign skills, hand-authored root, and settings.
        foreign = self.home / ".gemini" / "config" / "skills" / "rex"
        foreign.mkdir(parents=True)
        (foreign / "SKILL.md").write_text("rex\n", encoding="utf-8")
        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".claude" / "settings.json").write_text('{"theme":"dark"}\n')
        (self.home / ".gemini" / "GEMINI.md").write_text("# custom\n")

        def snapshot() -> dict[str, bytes]:
            return {
                str(p.relative_to(self.home)): p.read_bytes()
                for p in sorted(self.home.rglob("*"))
                if p.is_file()
            }

        before = snapshot()
        self.assertEqual(self.syncer.apply(dry_run=True), 0)
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.syncer.remove(dry_run=True), 0)
        self.assertEqual(snapshot(), before)

    def test_ignored_files_in_cached_checkout_fail_closed(self) -> None:
        import subprocess

        src_repo, _ = self._configure_local_source()
        # Add a .gitignore in the upstream skill source and re-pin.
        (src_repo / ".gitignore").write_text("*.ignored\n", encoding="utf-8")
        subprocess.run(["git", "add", ".gitignore"], cwd=src_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "add gitignore"], cwd=src_repo, check=True)
        new_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=src_repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        (self.repo / "sources.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "sources": [
                        {
                            "name": "skills-public",
                            "git": str(src_repo),
                            "ref": new_sha,
                            "skills_path": "skills",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.syncer.apply(), 0)

        cache_dir = self.home / ".agent-dotfiles" / "sources" / "skills-public"
        (cache_dir / "skills" / "github-cli" / "sneaky.ignored").write_text("pwn\n")
        self.assertNotEqual(self.syncer.apply(), 0)
        self.assertFalse(
            (self.home / ".agents" / "skills" / "github-cli" / "sneaky.ignored").exists()
        )

    def test_remove_blocks_out_of_home_and_symlink_persisted_state_writes(self) -> None:
        outside_json = self.root / "outside.json"
        outside_json.write_text('{"keep": true}\n', encoding="utf-8")
        outside_toml = self.root / "outside.toml"
        outside_toml.write_text(
            f"{sync.CODEX_MCP_BEGIN}\nfoo\n{sync.CODEX_MCP_END}\n", encoding="utf-8"
        )
        outside_md = self.root / "outside_overlay.md"
        outside_md.write_text(
            f"keep\n{sync.OVERLAY_BEGIN}\n\nrule\n\n{sync.OVERLAY_END}\n",
            encoding="utf-8",
        )

        # Also test a symlink planted at a legitimate path pointing outside home.
        (self.home / ".claude").mkdir(parents=True, exist_ok=True)
        symlink_settings = self.home / ".claude" / "settings.json"
        symlink_settings.symlink_to(outside_json)

        self.syncer.state["settings"] = {
            str(outside_json): {"keep": "overwritten"},
            str(symlink_settings): {"keep": "via-symlink"},
        }
        self.syncer.state["mcp"] = {str(outside_json): {"srv": {"url": "x"}}}
        self.syncer.state["codex_mcp"] = str(outside_toml)
        self.syncer.state["codex_skills"] = str(outside_toml)
        self.syncer.state["overlays"] = [str(outside_md)]

        self.assertEqual(self.syncer.remove(), 0)
        self.assertEqual(outside_json.read_text(), '{"keep": true}\n')
        self.assertIn(sync.CODEX_MCP_BEGIN, outside_toml.read_text())
        self.assertIn(sync.OVERLAY_BEGIN, outside_md.read_text())

    def test_legacy_neutral_skills_preserves_user_replacement_directory(self) -> None:
        self._configure_local_source()
        # Simulate pre-native state where neutral_skills recorded "example" (a
        # former symlink), but the user replaced it with their own directory.
        user_dir = self.home / ".agents" / "skills" / "example"
        user_dir.mkdir(parents=True)
        (user_dir / "SKILL.md").write_text("user owned replacement\n", encoding="utf-8")
        self.syncer.state["neutral_skills"] = ["example"]

        self.assertEqual(self.syncer.apply(), 0)
        self.assertTrue(user_dir.is_dir())
        self.assertEqual(
            (user_dir / "SKILL.md").read_text(), "user owned replacement\n"
        )

    def test_remove_blocks_in_home_target_via_symlinked_allowlist_entry(self) -> None:
        # Even if .claude/settings.json is a symlink pointing to an unrelated
        # in-home file, persisted state naming that unrelated file directly
        # must NOT match the allowlist.
        unrelated = self.home / "unrelated.json"
        unrelated.write_text('{"keep": true}\n', encoding="utf-8")
        (self.home / ".claude").mkdir(parents=True, exist_ok=True)
        (self.home / ".claude" / "settings.json").symlink_to(unrelated)

        self.syncer.state["settings"] = {str(unrelated): {"keep": "pwned"}}
        self.assertEqual(self.syncer.remove(), 0)
        self.assertEqual(unrelated.read_text(), '{"keep": true}\n')

    def test_remove_refuses_to_delete_through_symlinked_canonical_skills_root(
        self,
    ) -> None:
        external_dir = self.root / "external-skills"
        victim = external_dir / "github-cli"
        victim.mkdir(parents=True)
        (victim / "SKILL.md").write_text("precious external\n", encoding="utf-8")

        (self.home / ".agents").mkdir(parents=True, exist_ok=True)
        (self.home / ".agents" / "skills").symlink_to(external_dir)

        self.syncer.state["managed_skills"] = ["github-cli"]
        self.assertEqual(self.syncer.remove(), 0)
        self.assertTrue(
            (victim / "SKILL.md").is_file(),
            "remove() must never delete through a symlinked ~/.agents/skills root",
        )

    def test_legacy_symlink_pointing_independently_to_user_dir_is_preserved(
        self,
    ) -> None:
        self._configure_local_source()
        user_target = self.root / "user-github-cli"
        user_target.mkdir()
        (user_target / "SKILL.md").write_text("user target\n", encoding="utf-8")

        (self.home / ".claude" / "skills").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "github-cli").symlink_to(user_target)
        (self.home / ".agents" / "skills").mkdir(parents=True)
        canonical_link = self.home / ".agents" / "skills" / "github-cli"
        canonical_link.symlink_to(user_target)

        self.syncer.state["neutral_skills"] = ["github-cli"]
        self.assertEqual(self.syncer.apply(), 0)
        self.assertTrue(canonical_link.is_symlink())
        self.assertEqual(canonical_link.resolve(), user_target.resolve())
        # Independent Claude symlink pointing to the same user dir must NOT be
        # claimed by apply() or deleted by remove().
        self.assertNotIn(
            "github-cli",
            self.syncer.state.get("harness_skill_links", {}).get("claude", []),
        )
        self.assertEqual(self.syncer.remove(), 0)
        self.assertTrue((self.home / ".claude" / "skills" / "github-cli").is_symlink())
        self.assertTrue(canonical_link.is_symlink())

    def test_symlinked_claude_skills_root_does_not_qualify_for_legacy_migration(
        self,
    ) -> None:
        self._configure_local_source()
        external_parent = self.root / "external-claude-skills"
        user_target = external_parent / "github-cli"
        user_target.mkdir(parents=True)
        (user_target / "SKILL.md").write_text("user target\n", encoding="utf-8")

        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".claude" / "skills").symlink_to(external_parent)
        (self.home / ".agents" / "skills").mkdir(parents=True)
        canonical_link = self.home / ".agents" / "skills" / "github-cli"
        canonical_link.symlink_to(user_target)

        self.syncer.state["neutral_skills"] = ["github-cli"]
        self.assertEqual(self.syncer.apply(), 0)
        self.assertTrue(canonical_link.is_symlink())
        self.assertEqual(canonical_link.resolve(), user_target.resolve())

    def test_dotdot_symlink_traversal_in_harness_link_is_never_claimed_or_unlinked(
        self,
    ) -> None:
        self._configure_local_source()
        ext_root = self.root / "external"
        user_target = ext_root / "github-cli"
        user_target.mkdir(parents=True)
        (user_target / "SKILL.md").write_text("user skill\n", encoding="utf-8")
        (ext_root / "sub").mkdir()

        canonical_root = self.home / ".agents" / "skills"
        canonical_root.mkdir(parents=True)
        (canonical_root / "jump").symlink_to(ext_root / "sub")

        claude_skills = self.home / ".claude" / "skills"
        claude_skills.mkdir(parents=True)
        tricky_link = claude_skills / "github-cli"
        tricky_link.symlink_to(canonical_root / "jump" / ".." / "github-cli")

        self.assertEqual(self.syncer.apply(), 0)
        self.assertNotIn(
            "github-cli",
            self.syncer.state.get("harness_skill_links", {}).get("claude", []),
        )
        self.assertEqual(self.syncer.remove(), 0)
        self.assertTrue(tricky_link.is_symlink())
        self.assertEqual(tricky_link.resolve(), user_target.resolve())
