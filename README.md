# agent-dotfiles

Dotfiles for AI coding agents: one versioned repo that makes any machine,
running any supported harness, behave like the same agent.

Canonical instructions, hooks, agents, settings, and MCP declarations are
managed here and deployed at user scope by a pure Python 3 stdlib sync engine
(`scripts/sync.py`) backed by SHA-pinned git skill sources (`sources.json`) —
with zero third-party runtime dependencies.
Product requirements: [docs/PRD.md](docs/PRD.md); technical design:
[docs/SPEC.md](docs/SPEC.md).

**Repositories in this ecosystem (#9, #10):**

| Repository | Owns |
|---|---|
| `jonhill90/agent-dotfiles` (this repo) | canonical instructions, overlays, hooks, agents, settings, public MCP config, native sync engine (`scripts/sync.py`), SHA-pinned `sources.json`, and the skill *roster* (`settings/default-skills.txt`) — not skill content |
| [`jonhill90/skills`](https://github.com/jonhill90/skills) | portable public Agent Skills content, individually installable |
| `jonhill90/agent-evals` (private) | behavioral scenarios, counter-scenarios, harness runners, results/transcripts, scoring/arming tools, eval methodology |

This repository declares its skill source(s) as SHA-pinned git entries in
`sources.json` rather than vendoring skill content — it does not contain a
`skills/` directory.

## Supported Harnesses & Profiles

First-class multi-harness stack across `mac` and `jumpbox` profiles:

| Harness | Skills Path (symlinked from `~/.agents/skills/`) | Root Instruction File |
|---|---|---|
| **Antigravity (`agy`)** | `~/.gemini/config/skills/` | `~/.gemini/GEMINI.md` |
| **Claude Code** | `~/.claude/skills/` | `~/.claude/CLAUDE.md` |
| **Codex** | `~/.codex/skills/` | `~/.codex/AGENTS.md` |
| **Hermes** | `~/.hermes/skills/` | `~/.hermes/AGENTS.md` |

Optional legacy/companion harnesses (`copilot`, `pi`) continue to be updated
when their directories exist on disk.

- `--profile mac`: full desktop profile (includes desktop/browser Claude plugins).
- `--profile jumpbox`: headless Linux profile (omits GUI/browser-only Claude plugins).

## Install the Harness

On a new machine, clone and run the bootstrap or invoke `scripts/sync.py`
directly:

```bash
git clone https://github.com/jonhill90/agent-dotfiles.git
cd agent-dotfiles

# Preview every planned change without modifying $HOME
python3 scripts/sync.py apply --profile mac --dry-run

# Apply for macOS or headless Linux jumpbox
./install.sh --profile mac        # or: ./install.sh --profile jumpbox
python3 scripts/sync.py status
python3 scripts/sync.py doctor
```

**It does not prompt for MCP credentials** — set `CONTEXT7_API_KEY` in
`~/.zshrc.local` if you use Context7; `doctor` warns when it is unset.
Private or self-hosted MCP endpoints (such as a personal `hub-mcp` server)
stay in machine-local harness config rather than this public repository.

## Foreign Skill & Hand-Authored File Preservation

`scripts/sync.py` is strictly ownership-scoped:

- **Canonical skills** are synced into `~/.agents/skills/` and symlinked into
  `~/.claude/skills/`, `~/.codex/skills/`, `~/.gemini/config/skills/`, and
  `~/.hermes/skills/`.
- **Foreign/external skills** (such as `rex`, `herdr`, `t3-code`, `orca-cli`,
  `orchestration`, `remote-agent-harnesses`, `cua-driver`,
  `prompt-context-compiler`, or any skill installed by another tool) are never
  overwritten, never deleted, and never flagged as errors by `apply`, `doctor`,
  or `remove`.
- **Hand-authored root files** (any existing root instruction file without the
  `SYNC_MARKER` header) are preserved untouched; `sync.py` prints `[skip]`
  instead of overwriting them.
- **Settings and hooks** merge by key/entry ownership: foreign keys, foreign
  disabled-skill entries, and foreign Claude `PreToolUse` hooks survive every
  `apply` and `remove`.

## Install Individual Skills

Skill content lives in [`jonhill90/skills`](https://github.com/jonhill90/skills),
not here. Browse and select from the public collection directly:

```bash
npx skills add jonhill90/skills
npx skills add jonhill90/skills --skill primer
```

## Repository Model

```text
sources.json     SHA-pinned git skill sources (pure JSON, stdlib-parsed)
instructions/    Canonical global agent instructions + per-harness overlays
agents/          Reusable agent definitions
hooks/           Canonical hook scripts, harness-agnostic
settings/        Sync-managed config fragments (claude, copilot, pi, mcp)
                 plus default-skills.txt, the per-harness skill roster
scripts/         Native stdlib sync engine, repository validation, docs lint,
                 static-context measurement
tests/           Unit suite for scripts/ (behavioral evals live in the
                 private jonhill90/agent-evals repository — see #10)
docs/            Living product, architecture, and memory documentation
.claude/         Claude-specific repo-development configuration and hooks
.github/         GitHub Copilot instructions and repository automation
```

Canonical content lives in the top-level directories. Deployment is owned by
`scripts/sync.py`: it fetches SHA-pinned git sources into
`~/.agent-dotfiles/sources/`, copies rostered skills atomically into
`~/.agents/skills/`, symlinks them into each active harness's skill directory,
compiles `instructions/global.instructions.md` + overlays natively, installs
the global `no-coauthor-trailer` git hook, and merges settings and MCP config.

## Skill Sources

`sources.json` declares each skill source pinned to an immutable 40-character
commit SHA — never a branch or tag name (`scripts/validate_repository.py`'s
`validate_skill_source_pins` enforces this):

```json
{
  "version": 1,
  "sources": [
    {
      "name": "skills-public",
      "git": "https://github.com/jonhill90/skills.git",
      "ref": "<40-char-commit-sha>",
      "skills_path": "skills"
    }
  ]
}
```

During `sync.py apply`, each source is fetched into
`~/.agent-dotfiles/sources/<name>` and checked out detached at `ref`. The sync
engine verifies the checked-out `HEAD` matches the exact 40-character SHA
before copying any skill (fail-closed). If the cache is already at `ref`, no
network call is needed.

## Where a Skill Belongs

Decide this before writing anything. Most skills do **not** belong in this
repository, and nothing here should ever be copied into a project.

| Situation | Where it goes | Evidence bar |
|---|---|---|
| Useful in every project, every day, and shareable | author it in `jonhill90/skills`, roster it here (`settings/default-skills.txt`) | **applies** |
| Only true in one repository | that repo's `.claude/skills/` or `.agents/skills/` | none |
| Needed once, or maintained by someone else | project-local `npx skills add <owner/repo> --skill <name>` | none |

### Project skills

Put them in the project, next to the code they describe:

```text
your-project/
├── .claude/skills/deploy-widget/SKILL.md
└── .agents/skills/deploy-widget/SKILL.md
```

They travel with the repository, teammates get them by cloning, and they cost
nothing in any other project.

## Core Workflow Skills

The default roster is `settings/default-skills.txt` — currently a flat list of
thirteen names. Per-harness sections (`[claude]`, `[codex]`, `[antigravity]`,
`[hermes]`, `[copilot]`, `[pi]`) and `[benched]` with explicit reasons are
supported and validated.

| Skill | Purpose |
|---|---|
| `create-skill` | Design and validate portable skills with progressive disclosure |
| `failing-test-first` | Reproduce a bug with a failing test before fixing it |
| `github-cli` | Pull requests, issues, workflows, releases via `gh` |
| `linear` | Linear issues and projects via the Linear CLI |
| `memory-conventions` | Read and write durable memory with stable IDs and provenance |
| `obsidian` | Notes, vaults and daily notes via the Obsidian CLI |
| `safe-deletion` | Verify contents match their described purpose before deleting |
| `tmux` | Operate persistent interactive terminal sessions safely |
| `close-the-loop` | Confirm you have everything needed to finish a change before starting it |
| `dispatching-subagents` | Decide whether to delegate work to subagents, set isolation, verify output |
| `primer` | Orient in an unfamiliar codebase before starting work |
| `sanity-check` | Check reasoning with a second, independently-briefed reviewer |
| `supervised-lane-loop` | Run a long-lived supervisor loop over worker agent lanes |

## Authoring a New Skill

Skill content is authored in `jonhill90/skills` — never here. To roster a skill
that already exists upstream:

1. Add its name to `settings/default-skills.txt` here.
2. Bump the corresponding source's `ref` in `sources.json` to the new 40-char
   commit SHA.
3. Run repository validation and tests:

```bash
python3 scripts/validate_repository.py
python3 scripts/docs_lint.py
python3 -m unittest discover -s tests -v
```

## Content Boundaries

- Generic personal workflow improvements should originate here.
- Project-specific deployment and operational policy remains in its project.
- Employer repository material is research input only and is not copied,
  migrated, or adapted into this repository.

See [docs/provenance-manifest.md](docs/provenance-manifest.md) for adopt/adapt/author/reject
history, and [AGENTS.md](AGENTS.md) for contribution rules.
