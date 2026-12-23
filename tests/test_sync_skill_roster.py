"""Tests for per-harness skill roster scoping, symlinking, overrides, and modifiers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sync  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_helpers import SyncTestCase  # noqa: E402


class SkillRosterScopingTests(SyncTestCase):
    """Per-harness roster sections and canonical-to-harness skill symlinking."""

    SECTIONED = (
        "# shared roster (all harnesses)\n"
        "github-cli\n"
        "memory-conventions\n"
        "\n"
        "[copilot]\n"
        "safe-deletion\n"
        "\n"
        "[codex]\n"
        "tmux\n"
    )

    def write_roster(self, text: str) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            text, encoding="utf-8"
        )

    def seed_canonical_skills(self, *names: str) -> Path:
        canonical = self.home / ".agents" / "skills"
        canonical.mkdir(parents=True, exist_ok=True)
        for name in names:
            d = canonical / name
            d.mkdir(exist_ok=True)
            (d / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: {name} desc\n---\nbody\n",
                encoding="utf-8",
            )
        return canonical

    def test_flat_roster_stays_valid_and_is_shared_by_every_harness(self) -> None:
        self.write_roster("github-cli\nmemory-conventions\n")
        shared = sync.load_default_skills(self.repo)
        self.assertEqual(shared, ["github-cli", "memory-conventions"])
        for harness in sync.ALL_HARNESSES:
            self.assertEqual(
                sync.load_default_skills(self.repo, harness), shared
            )

    def test_named_harness_gets_shared_plus_its_section(self) -> None:
        self.write_roster(self.SECTIONED)
        self.assertEqual(
            sync.load_default_skills(self.repo),
            ["github-cli", "memory-conventions"],
        )
        self.assertEqual(
            sync.load_default_skills(self.repo, "copilot"),
            ["github-cli", "memory-conventions", "safe-deletion"],
        )
        self.assertEqual(
            sync.load_default_skills(self.repo, "codex"),
            ["github-cli", "memory-conventions", "tmux"],
        )
        self.assertEqual(
            sync.load_default_skills(self.repo, "claude"),
            ["github-cli", "memory-conventions"],
        )

    def test_union_covers_every_section(self) -> None:
        self.write_roster(self.SECTIONED)
        self.assertEqual(
            sync.roster_union(self.repo),
            ["github-cli", "memory-conventions", "safe-deletion", "tmux"],
        )

    def test_neutral_union_excludes_claude_only_skills(self) -> None:
        self.write_roster(self.SECTIONED + "\n[claude]\nprimer\n")
        self.assertEqual(
            sync.neutral_union(self.repo),
            ["github-cli", "memory-conventions", "safe-deletion", "tmux"],
        )

    def test_symlinks_only_each_harness_resolved_roster(self) -> None:
        self.write_roster(self.SECTIONED + "\n[claude]\nprimer\n")
        self.seed_canonical_skills(
            "github-cli", "memory-conventions", "safe-deletion", "tmux", "primer"
        )
        self.syncer.sync_harness_skill_links()
        self.assertEqual(
            sorted(p.name for p in (self.home / ".claude" / "skills").iterdir()),
            ["github-cli", "memory-conventions", "primer"],
        )
        self.assertEqual(
            sorted(p.name for p in (self.home / ".codex" / "skills").iterdir()),
            ["github-cli", "memory-conventions", "tmux"],
        )
        self.assertEqual(
            sorted(
                p.name
                for p in (self.home / ".gemini" / "config" / "skills").iterdir()
            ),
            ["github-cli", "memory-conventions"],
        )
        self.assertEqual(
            sorted(p.name for p in (self.home / ".hermes" / "skills").iterdir()),
            ["github-cli", "memory-conventions"],
        )

    def test_removing_from_a_section_removes_the_managed_symlink(self) -> None:
        self.write_roster(self.SECTIONED)
        self.seed_canonical_skills(
            "github-cli", "memory-conventions", "safe-deletion", "tmux"
        )
        self.syncer.sync_harness_skill_links()
        codex_skills = self.home / ".codex" / "skills"
        self.assertTrue((codex_skills / "tmux").is_symlink())

        self.write_roster("github-cli\nmemory-conventions\n")
        self.syncer.sync_harness_skill_links()
        self.assertFalse((codex_skills / "tmux").exists())
        self.assertTrue((codex_skills / "github-cli").is_symlink())

    def test_never_removes_a_link_or_dir_sync_did_not_create(self) -> None:
        self.write_roster("github-cli\n")
        self.seed_canonical_skills("github-cli", "hand-made")
        gemini_skills = self.home / ".gemini" / "config" / "skills"
        gemini_skills.mkdir(parents=True, exist_ok=True)
        (gemini_skills / "rex").mkdir()
        (gemini_skills / "hand-made").symlink_to(
            self.home / ".agents" / "skills" / "hand-made"
        )
        self.syncer.sync_harness_skill_links()
        self.assertTrue(
            (gemini_skills / "rex").is_dir(),
            "foreign skill dirs must survive",
        )
        self.assertTrue(
            (gemini_skills / "hand-made").is_symlink(),
            "unmanaged links must survive — removal is state-tracked",
        )


class RosterReportingTests(SyncTestCase):
    def setUp(self) -> None:
        super().setUp()
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[copilot]\nsafe-deletion\n", encoding="utf-8"
        )

    def test_resolved_rosters_are_reported(self) -> None:
        report = self.syncer.roster_report()
        self.assertEqual(report["claude"], ["github-cli"])
        self.assertEqual(report["copilot"], ["github-cli", "safe-deletion"])
        self.assertEqual(report["antigravity"], ["github-cli"])
        self.assertEqual(report["hermes"], ["github-cli"])
        self.assertEqual(report["pi"], ["github-cli"])

    def test_doctor_flags_retired_managed_skill_drift(self) -> None:
        neutral = self.home / ".agents" / "skills"
        (neutral / "stale-skill").mkdir(parents=True)
        self.syncer.state["managed_skills"] = ["stale-skill"]
        names = dict(self.syncer.doctor_checks({}))
        self.assertIn("neutral-roster-drift", names)
        self.assertFalse(names["neutral-roster-drift"][0])

    def test_doctor_passes_with_foreign_skills_present(self) -> None:
        neutral = self.home / ".agents" / "skills"
        (neutral / "rex").mkdir(parents=True)
        (neutral / "herdr").mkdir(parents=True)
        names = dict(self.syncer.doctor_checks({}))
        self.assertTrue(names["neutral-roster-drift"][0])


class ClaudeSkillOverrideTests(SyncTestCase):
    def test_skills_excluded_from_claude_are_turned_off(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[codex]\nsanity-check\n\n[pi]\nsanity-check\n",
            encoding="utf-8",
        )
        self.assertEqual(
            sync.claude_skill_overrides(self.repo), {"sanity-check": "off"}
        )

    def test_flat_roster_produces_no_overrides(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\nmemory-conventions\n", encoding="utf-8"
        )
        self.assertEqual(sync.claude_skill_overrides(self.repo), {})

    def test_claude_scoped_skills_are_not_turned_off(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[claude]\nprimer\n", encoding="utf-8"
        )
        self.assertEqual(sync.claude_skill_overrides(self.repo), {})


class NameOnlyRosterTests(SyncTestCase):
    def roster(self, text: str) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            text, encoding="utf-8"
        )

    def test_modifier_is_stripped_from_the_resolved_roster(self) -> None:
        self.roster("github-cli\nobsidian @name-only\n")
        self.assertEqual(
            sync.load_default_skills(self.repo), ["github-cli", "obsidian"]
        )

    def test_name_only_skill_is_still_installed(self) -> None:
        self.roster("github-cli\nobsidian @name-only\n")
        self.assertIn("obsidian", sync.roster_union(self.repo))
        self.assertIn("obsidian", sync.neutral_union(self.repo))

    def test_override_is_name_only_not_off(self) -> None:
        self.roster("github-cli\nobsidian @name-only\n")
        self.assertEqual(
            sync.claude_skill_overrides(self.repo), {"obsidian": "name-only"}
        )

    def test_name_only_and_off_coexist(self) -> None:
        self.roster("github-cli\nobsidian @name-only\n\n[codex]\nsanity-check\n")
        self.assertEqual(
            sync.claude_skill_overrides(self.repo),
            {"obsidian": "name-only", "sanity-check": "off"},
        )

    def test_modifier_applies_inside_a_harness_section(self) -> None:
        self.roster("github-cli\n\n[claude]\nprimer @name-only\n")
        self.assertEqual(
            sync.claude_skill_overrides(self.repo), {"primer": "name-only"}
        )

    def test_unknown_modifier_is_refused_rather_than_ignored(self) -> None:
        self.roster("github-cli\nobsidian @nmae-only\n")
        with self.assertRaises(ValueError) as caught:
            sync.load_skill_roster(self.repo)
        self.assertIn("@nmae-only", str(caught.exception))

    def test_skill_modifiers_reports_only_annotated_skills(self) -> None:
        self.roster("github-cli\nobsidian @name-only\n")
        self.assertEqual(sync.skill_modifiers(self.repo), {"obsidian": "name-only"})


class CopilotDisabledSkillsTests(SyncTestCase):
    def test_skills_excluded_from_copilot_are_disabled(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[codex]\nsanity-check\n\n[pi]\nsanity-check\n",
            encoding="utf-8",
        )
        self.assertEqual(sync.copilot_disabled_skills(self.repo), ["sanity-check"])

    def test_flat_roster_disables_nothing(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\nmemory-conventions\n", encoding="utf-8"
        )
        self.assertEqual(sync.copilot_disabled_skills(self.repo), [])

    def test_copilot_scoped_skills_are_not_disabled(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[copilot]\nsanity-check\n", encoding="utf-8"
        )
        self.assertEqual(sync.copilot_disabled_skills(self.repo), [])


class CodexSkillDisableTests(SyncTestCase):
    def test_excluded_skills_render_as_disabled_entries(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[pi]\nsanity-check\n", encoding="utf-8"
        )
        self.assertEqual(sync.codex_disabled_skills(self.repo), ["sanity-check"])

    def test_codex_scoped_skills_are_not_disabled(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[codex]\nsanity-check\n", encoding="utf-8"
        )
        self.assertEqual(sync.codex_disabled_skills(self.repo), [])

    def test_block_is_written_and_leaves_foreign_entries_alone(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[pi]\nsanity-check\n", encoding="utf-8"
        )
        codex = self.home / ".codex"
        codex.mkdir(parents=True, exist_ok=True)
        config = codex / "config.toml"
        config.write_text(
            '[[skills.config]]\nname = "github:yeet"\nenabled = false\n',
            encoding="utf-8",
        )
        sync.Sync(self.repo, self.home).merge_codex_skills()
        text = config.read_text(encoding="utf-8")
        self.assertIn('name = "sanity-check"', text)
        self.assertIn('name = "github:yeet"', text)
        self.assertIn(sync.CODEX_SKILLS_BEGIN, text)

    def test_block_is_removed_when_nothing_is_excluded(self) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\n\n[pi]\nsanity-check\n", encoding="utf-8"
        )
        codex = self.home / ".codex"
        codex.mkdir(parents=True, exist_ok=True)
        s = sync.Sync(self.repo, self.home)
        s.merge_codex_skills()
        self.assertIn(
            "sanity-check", (codex / "config.toml").read_text(encoding="utf-8")
        )
        (self.repo / "settings" / "default-skills.txt").write_text(
            "github-cli\nsanity-check\n", encoding="utf-8"
        )
        sync.Sync(self.repo, self.home).merge_codex_skills()
        self.assertNotIn(
            "sanity-check", (codex / "config.toml").read_text(encoding="utf-8")
        )


class ListOwnershipTests(SyncTestCase):
    def _roster(self, body: str) -> None:
        (self.repo / "settings" / "default-skills.txt").write_text(
            body, encoding="utf-8"
        )

    def _live(self) -> Path:
        p = self.home / ".copilot" / "settings.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def test_stale_wrapper_entry_is_withdrawn_when_the_roster_changes(self) -> None:
        live = self._live()
        live.write_text("{}", encoding="utf-8")
        (self.repo / "settings" / "copilot").mkdir(parents=True, exist_ok=True)
        (self.repo / "settings" / "copilot" / "settings.json").write_text(
            "{}", encoding="utf-8"
        )

        self._roster("github-cli\n\n[codex]\nsanity-check\n")
        s = sync.Sync(self.repo, self.home)
        s.merge_settings("copilot", live)
        self.assertEqual(
            json.loads(live.read_text())["disabledSkills"], ["sanity-check"]
        )

        self._roster("github-cli\nsanity-check\n")
        s.merge_settings("copilot", live)
        self.assertEqual(json.loads(live.read_text()).get("disabledSkills"), [])

    def test_foreign_entry_survives_a_roster_change(self) -> None:
        live = self._live()
        live.write_text(
            json.dumps({"disabledSkills": ["vendor-thing"]}), encoding="utf-8"
        )
        (self.repo / "settings" / "copilot").mkdir(parents=True, exist_ok=True)
        (self.repo / "settings" / "copilot" / "settings.json").write_text(
            "{}", encoding="utf-8"
        )

        self._roster("github-cli\n\n[codex]\nsanity-check\n")
        s = sync.Sync(self.repo, self.home)
        s.merge_settings("copilot", live)
        self._roster("github-cli\nsanity-check\n")
        s.merge_settings("copilot", live)
        self.assertEqual(
            json.loads(live.read_text())["disabledSkills"], ["vendor-thing"]
        )
