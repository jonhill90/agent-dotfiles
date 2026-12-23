"""General-purpose helpers used across the sync modules."""

from __future__ import annotations

import json
import re
from pathlib import Path

from sync_constants import OVERLAY_FILES, SAFE_NAME_RE, SYNC_MARKER

CORPORATE_MOUNT_HINTS = ("OneDrive-SharedLibraries",)


def is_sync_managed(text: str) -> bool:
    """True iff the file starts with SYNC_MARKER on its first line.

    Substring checks are unsafe: a hand-authored file quoting SYNC_MARKER in
    prose or documentation must never be mistaken for a sync-managed file.
    """
    return text == SYNC_MARKER or text.startswith(SYNC_MARKER + "\n")


def validate_safe_name(value: str, label: str = "name") -> str:
    """Reject traversal, path separators, leading dots, and control chars."""
    if not isinstance(value, str) or not SAFE_NAME_RE.fullmatch(value):
        raise ValueError(
            f"unsafe {label} {value!r}: must match {SAFE_NAME_RE.pattern}"
        )
    if value in (".", ".."):
        raise ValueError(f"unsafe {label} {value!r}")
    return value


def validate_relative_subpath(value: str, label: str = "path") -> Path:
    """Validate a clean relative path with no '..' or absolute root."""
    if not isinstance(value, str) or not value.strip() or "\\" in value or "\x00" in value:
        raise ValueError(f"unsafe {label} {value!r}")
    rel = Path(value)
    if rel.is_absolute() or not rel.parts:
        raise ValueError(f"unsafe {label} {value!r}: must be relative")
    for part in rel.parts:
        if part in ("", ".", ".."):
            raise ValueError(f"unsafe {label} {value!r}: invalid segment {part!r}")
        validate_safe_name(part, label=f"{label} segment")
    return rel


def ensure_within(
    base: Path, target: Path, label: str = "path", follow_leaf: bool = True
) -> Path:
    """Verify `target` lies strictly inside `base` (never equal or outside).

    When `follow_leaf=False`, resolves `base` and `target.parent` without
    following a leaf symlink — required when checking managed symlinks whose
    targets intentionally live in `~/.agents/skills/`.
    """
    base_resolved = base.resolve(strict=False)
    if follow_leaf:
        target_resolved = target.resolve(strict=False)
    else:
        if target.name in ("", ".", ".."):
            raise ValueError(f"unsafe {label}: {target}")
        target_resolved = target.parent.resolve(strict=False) / target.name
    if target_resolved == base_resolved or not target_resolved.is_relative_to(
        base_resolved
    ):
        raise ValueError(
            f"unsafe {label}: {target} escapes containment root {base}"
        )
    return target


def no_symlink_components_under(base: Path, target: Path) -> bool:
    """True iff `target` is lexically inside `base` and neither `target` nor
    any intermediate path component under `base` is a symlink."""
    base_resolved = base.resolve(strict=False)
    rel: Path | None = None
    for candidate_base in (base, base_resolved):
        try:
            rel = target.relative_to(candidate_base)
            break
        except ValueError:
            continue
    if rel is None or not rel.parts:
        return False
    cursor = base_resolved
    for part in rel.parts:
        if part in ("", ".", ".."):
            return False
        cursor = cursor / part
        if cursor.is_symlink():
            return False
    return True


def is_corporate_mount(path: str) -> bool:
    if any(hint in path for hint in CORPORATE_MOUNT_HINTS):
        return True
    for part in Path(path).parts:
        if part.startswith("OneDrive-") and part != "OneDrive-Personal":
            return True
    return False


def strip_frontmatter(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0] == "---":
        try:
            closing = lines.index("---", 1)
            return "\n".join(lines[closing + 1 :]).lstrip("\n")
        except ValueError:
            pass
    return text


def resolve_hook_commands(hooks_block: dict, repo: Path) -> dict:
    """Rewrite `"command": "hooks/<script>"` entries in a Claude Code hooks
    block to this repo's absolute path. The fragment checked into
    settings/claude/settings.json stays repo-relative and portable; only the
    live ~/.claude/settings.json needs an absolute path because Claude Code
    invokes hook commands from whatever cwd the session is in.
    """
    resolved = json.loads(json.dumps(hooks_block))  # deep copy, JSON-safe
    for entries in resolved.values():
        if not isinstance(entries, list):
            continue
        for matcher_entry in entries:
            for hook in matcher_entry.get("hooks", []):
                command = hook.get("command", "")
                if command.startswith("hooks/"):
                    hook["command"] = str(repo / command)
    return resolved


def deep_merge(base: dict, patch: dict) -> dict:
    out = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _description_of(skill_md: Path) -> str:
    """A skill's `description`, whitespace-normalised, or "" if unreadable."""
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError:
        return ""
    match = re.search(r"^description:\s*(.*?)(?=^\w+:|^---)", text, re.M | re.S)
    return " ".join(match.group(1).split()) if match else ""


def overlay_body(repo: Path, harness: str) -> str:
    """An overlay's content, or "" when it is a placeholder.

    Strips HTML comments and top-level `# Title` headings while preserving
    `##` subsections and body prose. A file that documents itself as
    intentionally empty produces no block.
    """
    name = OVERLAY_FILES.get(harness)
    if not name:
        return ""
    path = repo / "instructions" / "overlays" / name
    if not path.is_file():
        return ""
    raw = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    lines: list[str] = []
    for line in raw.splitlines():
        if re.match(r"^#\s+", line):
            continue
        lines.append(line)
    body = "\n".join(lines).strip()
    if not body or "intentionally empty" in body.lower():
        return ""
    return body
