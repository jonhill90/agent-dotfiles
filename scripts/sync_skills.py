"""Skill-roster and sources.json manifest resolution (stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path

from sync_constants import NEUTRAL_HARNESSES
from sync_util import validate_relative_subpath, validate_safe_name

# Per-entry roster modifiers. `name-only` is Claude Code's third
# `skillOverrides` state: the skill stays installed and invocable, but its
# description is not charged until it fires.
SKILL_MODIFIERS = frozenset({"name-only"})

# Reserved section name: a skill that is authored but deliberately withheld
# from every harness's roster, with a stated reason.
BENCH_SECTION = "benched"


def _split_modifier(entry: str) -> tuple[str, str | None]:
    """`obsidian @name-only` -> ("obsidian", "name-only")."""
    name, _, rest = entry.partition("@")
    name = name.strip()
    modifier = rest.strip() or None
    if modifier is not None and modifier not in SKILL_MODIFIERS:
        raise ValueError(
            f"unknown roster modifier @{modifier} on {name!r}; "
            f"known: {', '.join(sorted(SKILL_MODIFIERS))}"
        )
    return name, modifier


def load_skill_roster(repo: Path) -> tuple[list[str], dict[str, list[str]]]:
    """Parse `settings/default-skills.txt` into (shared, per-harness sections)."""
    shared, sections, _, _ = _parse_skill_roster(repo)
    return shared, sections


def skill_modifiers(repo: Path) -> dict[str, str]:
    """Roster entries carrying a modifier, as `{skill: modifier}`."""
    return _parse_skill_roster(repo)[2]


def benched_skills(repo: Path) -> dict[str, str]:
    """Skills authored but deliberately withheld, as `{skill: reason}`."""
    return _parse_skill_roster(repo)[3]


def _parse_skill_roster(
    repo: Path,
) -> tuple[list[str], dict[str, list[str]], dict[str, str], dict[str, str]]:
    roster = repo / "settings" / "default-skills.txt"
    shared: list[str] = []
    sections: dict[str, list[str]] = {}
    modifiers: dict[str, str] = {}
    benched: dict[str, str] = {}
    current: list[str] | None = None
    in_bench = False
    for raw in roster.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            header = line[1:-1].strip().lower()
            if header == BENCH_SECTION:
                in_bench = True
                current = None
            else:
                in_bench = False
                current = sections.setdefault(header, [])
            continue
        if in_bench:
            name, _, reason = line.partition("#")
            benched[validate_safe_name(name.strip(), label="benched skill")] = reason.strip()
            continue
        name, modifier = _split_modifier(line)
        validate_safe_name(name, label="skill name")
        if modifier is not None:
            modifiers[name] = modifier
        (shared if current is None else current).append(name)
    return shared, sections, modifiers, benched


def load_default_skills(repo: Path, harness: str | None = None) -> list[str]:
    """Resolved roster: shared alone, or shared + that harness's section."""
    shared, sections = load_skill_roster(repo)
    if harness is None:
        return shared
    return shared + sections.get(harness.lower(), [])


def roster_union(repo: Path) -> list[str]:
    """Every skill any harness asks for."""
    shared, sections = load_skill_roster(repo)
    names = set(shared)
    for values in sections.values():
        names.update(values)
    return sorted(names)


def neutral_union(repo: Path) -> list[str]:
    """What the shared `~/.agents/skills` path contains for the neutral trio."""
    shared, sections = load_skill_roster(repo)
    names = set(shared)
    for harness in NEUTRAL_HARNESSES:
        names.update(sections.get(harness, []))
    return sorted(names)


def claude_skill_overrides(repo: Path) -> dict[str, str]:
    """`skillOverrides` entries that enforce Claude Code's resolved roster."""
    claude = set(load_default_skills(repo, "claude"))
    overrides = {name: "off" for name in roster_union(repo) if name not in claude}
    for name, modifier in skill_modifiers(repo).items():
        if modifier == "name-only" and name in claude:
            overrides[name] = "name-only"
    return overrides


def copilot_disabled_skills(repo: Path) -> list[str]:
    """`disabledSkills` entries that enforce Copilot's resolved roster."""
    copilot = set(load_default_skills(repo, "copilot"))
    return [name for name in roster_union(repo) if name not in copilot]


def codex_disabled_skills(repo: Path) -> list[str]:
    """Skill names Codex's resolved roster excludes."""
    codex = set(load_default_skills(repo, "codex"))
    return [name for name in roster_union(repo) if name not in codex]


def pi_disabled_skills(repo: Path) -> list[str]:
    """Denylist entries enforcing Pi's resolved roster."""
    pi = set(load_default_skills(repo, "pi"))
    return [
        f"-skills/{name}/SKILL.md"
        for name in roster_union(repo)
        if name not in pi
    ]


def load_sources_manifest(repo: Path) -> list[dict[str, str]]:
    """Load SHA-pinned skill source declarations from `sources.json`."""
    manifest = repo / "sources.json"
    if not manifest.is_file():
        return []
    data = json.loads(manifest.read_text(encoding="utf-8"))
    raw_sources = data.get("sources", [])
    if not isinstance(raw_sources, list):
        raise ValueError("sources.json 'sources' must be a list")
    normalized: list[dict[str, str]] = []
    for entry in raw_sources:
        if not isinstance(entry, dict):
            continue
        raw_name = str(entry.get("name", "")).strip()
        if raw_name:
            validate_safe_name(raw_name, label="source name")
        raw_skills_path = str(entry.get("skills_path", "skills")).strip() or "skills"
        validate_relative_subpath(raw_skills_path, label="skills_path")
        normalized.append(
            {
                "name": raw_name,
                "git": str(entry.get("git", "")).strip(),
                "ref": str(entry.get("ref", "")).strip(),
                "skills_path": raw_skills_path,
            }
        )
    return normalized


def skill_source_names(repo: Path) -> list[str]:
    """Declared source names in `sources.json`."""
    return [entry["name"] for entry in load_sources_manifest(repo) if entry["name"]]


def declared_skill_source_pins(repo: Path) -> dict[str, str]:
    """Mapping of source name -> pinned 40-char commit SHA from `sources.json`."""
    return {
        entry["name"]: entry["ref"]
        for entry in load_sources_manifest(repo)
        if entry["name"] and entry["ref"]
    }
