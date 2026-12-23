# Sync Engine, Manifests, Profiles, and Harnesses

Code-verified reference for `scripts/sync.py` (pure Python 3 standard library),
`sources.json`, `settings/default-skills.txt`, and `install.sh`.

Source files: `scripts/sync.py`, `scripts/sync_constants.py`,
`scripts/sync_sources.py`, `scripts/sync_root_files.py`,
`scripts/sync_settings_merge.py`, `scripts/sync_commands.py`, `install.sh`.

## `sources.json` Schema

Skill content lives in upstream repositories (not vendored here) and is
declared in `sources.json` at the repository root:

```json
{
  "version": 1,
  "sources": [
    {
      "name": "skills-public",
      "git": "https://github.com/jonhill90/skills.git",
      "ref": "<40-char lowercase hex commit SHA>",
      "skills_path": "skills"
    }
  ]
}
```

| Field | Required | Validation Rule (`validate_skill_source_pins` & `sync_sources.py`) |
|---|---|---|
| `version` | Informational | Conventional manifest schema version (`1`); `sync_skills.py` and `validate_skill_source_pins` validate `sources[]` entries rather than enforcing `version` |
| `sources[].name` | Yes | Safe name (`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`); used as cache directory name under `~/.agent-dotfiles/sources/<name>` |
| `sources[].git` | Yes | Non-empty git clone URL |
| `sources[].ref` | Yes | Exact 40-character hexadecimal commit SHA — branches and tags are rejected |
| `sources[].skills_path` | Optional (default `"skills"`) | Relative subpath inside the source repo containing `<skill>/SKILL.md` directories (path traversal rejected) |

**Fail-closed checkout verification:** During `sync.py apply`, each source is
fetched into `~/.agent-dotfiles/sources/<name>` and checked out detached at
`ref`. Before copying any skill, `sync_sources.py` runs `git rev-parse --verify
HEAD^{commit}` and `git status --porcelain --untracked-files=all --ignored=matching`
and refuses dirty or mismatched caches. Any symlink inside a skill directory
that escapes its skill root is also rejected.

## Skill Roster (`settings/default-skills.txt`)

`settings/default-skills.txt` controls which skills from `sources.json` are
installed into `~/.agents/skills/` and linked per harness:

- **Top-level lines** (before any `[section]`): shared across all harnesses.
- **Per-harness sections** (`[claude]`, `[codex]`, `[antigravity]`, `[hermes]`,
  `[copilot]`, `[pi]`): skills scoped only to that harness.
- **`[benched]` section**: authored upstream skills deliberately withheld from
  every roster; every benched line MUST include an inline `# <reason>` comment
  and MUST NOT also appear in a rostered section (`validate_skill_bench`).

## Machine Profiles (`mac` vs `jumpbox`)

`scripts/sync_constants.py` defines two profiles. Default auto-detection
(`default_profile()`): `mac` on macOS (`darwin`), `jumpbox` on Linux. Override
with `--profile mac` or `--profile jumpbox`.

| Setting | `mac` | `jumpbox` |
|---|---|---|
| `headless` | `False` | `True` |
| First-class harnesses (`harnesses` & `skill_link_harnesses`) | `claude`, `codex`, `antigravity`, `hermes` | `claude`, `codex`, `antigravity`, `hermes` |
| Optional companion harnesses (`optional_harnesses`) | `copilot`, `pi` | `copilot`, `pi` |
| Desktop browser Claude plugins (`playwright@claude-plugins-official`) | Included in `~/.claude/settings.json` | Excluded (`HEADLESS_EXCLUDED_CLAUDE_PLUGINS`) |

## Supported Harnesses and Target Paths

| Harness | Tier in `sync.py` | Skills Surface | Compiled Root Instruction File(s) | Settings / MCP Surfaces |
|---|---|---|---|---|
| **Antigravity (`agy`)** | First-class | `~/.gemini/config/skills/<skill>` → `~/.agents/skills/<skill>` | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity-cli/AGENTS.md` | Overlay `instructions/overlays/antigravity.md` (if present) |
| **Claude Code** | First-class | `~/.claude/skills/<skill>` → `~/.agents/skills/<skill>` | `~/.claude/CLAUDE.md` | `~/.claude/settings.json` (plugins, hooks, prefs), `~/.claude.json` (`mcpServers`) |
| **Codex** | First-class | `~/.codex/skills/<skill>` → `~/.agents/skills/<skill>` | `~/.codex/AGENTS.md` | `~/.codex/config.toml` (managed marker blocks for skills & MCP) |
| **Hermes** | First-class | `~/.hermes/skills/<skill>` → `~/.agents/skills/<skill>` | `~/.hermes/AGENTS.md` | Overlay `instructions/overlays/hermes.md` (if present) |
| **GitHub Copilot** | Optional (when `~/.copilot` exists) | Reads `~/.agents/skills/` natively | `~/.copilot/AGENTS.md`, `~/.copilot/copilot-instructions.md` | `~/.copilot/settings.json` (`disabledSkills`), `~/.copilot/mcp-config.json` |
| **Pi** | Optional (when `~/.pi/agent` exists or `pi` is on `PATH`) | Reads `~/.agents/skills/` natively | `~/.pi/agent/AGENTS.md` | `~/.pi/agent/settings.json` (`skills` denylist) |
| **OpenCode** | Shared-root interop | Reads `~/.agents/skills/` natively | Not written by `sync.py` (legacy marker-owned `~/.config/opencode/AGENTS.md` is torn down iff `SYNC_MARKER`-owned; hand-authored files untouched) | Machine-local |
| **Oh My Pi (`omp`)** | Shared-root interop | Reads `~/.agents/skills/` natively | Not written by `sync.py` (hand-authored files untouched) | Machine-local |

## CLI Commands (`scripts/sync.py`)

| Command | Purpose |
|---|---|
| `python3 scripts/sync.py apply [--profile mac\|jumpbox] [--dry-run] [--skip-fetch]` | Fetch verified sources, copy rostered skills into `~/.agents/skills/`, link harness skill dirs, compile root instructions + overlays, tear down retired marker-owned roots, install global `commit-msg` git hook (`no-coauthor-trailer`), and merge settings/MCP |
| `python3 scripts/sync.py status [--profile mac\|jumpbox]` | Report active profile, per-harness rosters, cached source SHAs, stale pins, instruction drift, and projected MCP status |
| `python3 scripts/sync.py doctor [--profile mac\|jumpbox]` | Verify `git` CLI, roster/instruction drift, global git hook, source pin match, required `${VAR}` MCP env vars, and harness root files |
| `python3 scripts/sync.py remove [--dry-run]` | Reverse ONLY artifacts recorded in `~/.agent-dotfiles/state.json` (managed symlinks, managed skills, marker-owned roots, merged settings keys, MCP blocks) |

## Ownership and Preservation Guarantees

All managed state is persisted in `~/.agent-dotfiles/state.json`:

1. **Foreign skills preserved:** Pre-existing unmanaged directories or symlinks
   pointing outside `~/.agents/skills/<name>` are skipped (`[skip]`), never
   overwritten, and never deleted on `apply` or `remove`. A pre-existing
   harness symlink that already points directly to our canonical
   `~/.agents/skills/<name>` for a rostered skill is adopted into managed state
   (and can be unlinked on skill retirement or `remove`).
2. **User-retargeted symlinks preserved:** If a previously managed symlink is
   repointed elsewhere by the operator, `sync.py` drops it from managed state
   and leaves it untouched.
3. **Hand-authored root files preserved:** Existing root instruction files
   without `<!-- Generated by agent-dotfiles sync; edits will be overwritten -->`
   are never overwritten.
4. **Foreign settings and hooks preserved on `apply`:** Settings merge tracks
   managed keys and list items (`settings_lists`) separately so foreign keys,
   foreign disabled-skill entries, and foreign Claude `PreToolUse` hooks are
   preserved during `apply`. During `remove`, unmanaged top-level keys remain
   untouched while managed top-level keys are restored to their pre-install
   snapshots (so foreign entries added *after* initial `apply` inside a managed
   key such as `hooks` or `disabledSkills` are reverted to the pre-install value).
5. **Subprocess `$HOME` isolation:** Every git subprocess inherits `HOME` from
   `Sync.home`, so isolated dry-runs and `tests/` never mutate the caller's real
   `$HOME`.
