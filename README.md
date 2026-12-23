# agent-dotfiles

Dotfiles for AI coding agents: one versioned repository that makes any macOS or
Linux machine, running any supported harness, behave like the same agent.

Canonical instructions, hooks, agents, settings, and public MCP declarations
live here and deploy at user scope through a pure Python 3 standard-library
sync engine (`scripts/sync.py`) backed by SHA-pinned git skill sources
(`sources.json`) — zero third-party runtime dependencies.

## Architecture

```mermaid
flowchart LR
  subgraph repo["jonhill90/agent-dotfiles"]
    SRC["sources.json<br/>(40-char SHA pins)"]
    ROSTER["settings/default-skills.txt<br/>(roster + benched)"]
    INSTR["instructions/<br/>global + overlays"]
    CFG["hooks/ · settings/ · agents/"]
  end

  SYNC["scripts/sync.py<br/>(Python 3 stdlib · mac | jumpbox)"]
  CACHE["~/.agent-dotfiles/sources/<br/>(verified git checkouts)"]
  CANON["~/.agents/skills/<br/>(canonical skill store)"]

  subgraph harnesses["User-Scope Harness Surfaces"]
    AGY["Antigravity (agy)<br/>~/.gemini/config/skills/ · GEMINI.md"]
    CC["Claude Code<br/>~/.claude/skills/ · CLAUDE.md · settings.json"]
    CX["Codex<br/>~/.codex/skills/ · AGENTS.md · config.toml"]
    HM["Hermes<br/>~/.hermes/skills/ · AGENTS.md"]
    OPT["Optional when present<br/>Copilot (~/.copilot) · Pi (~/.pi/agent)"]
  end

  SRC --> SYNC
  ROSTER --> SYNC
  INSTR --> SYNC
  CFG --> SYNC
  SYNC -->|"git fetch + HEAD verify"| CACHE
  CACHE -->|"atomic copy (rostered only)"| CANON
  CANON -->|"symlinks (foreign preserved)"| AGY & CC & CX & HM
  SYNC -->|"compiled instructions + merged settings/MCP"| AGY & CC & CX & HM & OPT
```

## Quickstart

```bash
git clone https://github.com/jonhill90/agent-dotfiles.git
cd agent-dotfiles

# Preview every planned change without modifying $HOME
python3 scripts/sync.py apply --profile mac --dry-run

# Apply for macOS desktop or headless Linux jumpbox
./install.sh --profile mac        # or: ./install.sh --profile jumpbox
python3 scripts/sync.py status
python3 scripts/sync.py doctor
```

- `--profile mac`: full desktop profile (includes desktop/browser Claude plugins).
- `--profile jumpbox`: headless Linux profile (omits GUI/browser-only Claude plugins).
- **No credential prompts:** set `CONTEXT7_API_KEY` in `~/.zshrc.local` if you use
  Context7; `doctor` warns when unset. Private or self-hosted MCP endpoints stay
  in machine-local config, never in this public repository.

## Supported Harnesses

| Harness | Sync Tier | Skills Surface | Root Instruction File(s) |
|---|---|---|---|
| **Antigravity (`agy`)** | First-class | `~/.gemini/config/skills/` (symlinked) | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity-cli/AGENTS.md` |
| **Claude Code** | First-class | `~/.claude/skills/` (symlinked) | `~/.claude/CLAUDE.md` |
| **Codex** | First-class | `~/.codex/skills/` (symlinked) | `~/.codex/AGENTS.md` |
| **Hermes** | First-class | `~/.hermes/skills/` (symlinked) | `~/.hermes/AGENTS.md` |
| **GitHub Copilot** | Optional (when `~/.copilot` exists) | Reads `~/.agents/skills/` | `~/.copilot/AGENTS.md`, `~/.copilot/copilot-instructions.md` |
| **Pi** | Optional (when `~/.pi/agent` exists or `pi` is on `PATH`) | Reads `~/.agents/skills/` | `~/.pi/agent/AGENTS.md` |
| **OpenCode / Oh My Pi (`omp`)** | Interop via `~/.agents/skills/` | Reads `~/.agents/skills/` | Not written by `sync.py` (hand-authored files untouched) |

Full manifest, profile, and preservation details: [docs/reference/sync-and-profiles.md](docs/reference/sync-and-profiles.md).

## Ownership & Preservation Guarantees

`scripts/sync.py` is strictly ownership-scoped (tracked in `~/.agent-dotfiles/state.json`):

- **Foreign skills** (unmanaged directories or symlinks pointing outside `~/.agents/skills/<name>`) are never overwritten, deleted, or flagged as errors by `apply`, `doctor`, or `remove`.
- **Hand-authored root files** lacking `SYNC_MARKER` are preserved untouched (`[skip]`).
- **Foreign settings keys, disabled-skill entries, and Claude `PreToolUse` hooks** are preserved during `apply` (on `remove`, managed top-level keys restore to their pre-install snapshot while unmanaged top-level keys remain untouched).

## Repository Layout

| Path | Owns |
|---|---|
| `sources.json` | Immutable 40-character SHA-pinned git skill sources |
| `instructions/` | Canonical `global.instructions.md` + per-harness overlays |
| `hooks/` | Harness-agnostic guard scripts and git `commit-msg` hook ([hooks/README.md](hooks/README.md)) |
| `settings/` | Merge-patch config fragments, public MCP servers, and `default-skills.txt` roster ([settings/README.md](settings/README.md)) |
| `agents/` | Reusable agent definitions (`code-reviewer.md`, `researcher.md`) |
| `scripts/` | Pure-stdlib sync engine (`sync.py`), repository validator, and docs/memory linters |
| `tests/` | Offline `unittest` suite for `scripts/` and `hooks/` |
| `docs/` | Kind-organized documentation ([docs/README.md](docs/README.md)) |

Skill implementations live in [`jonhill90/skills`](https://github.com/jonhill90/skills)
(individually installable via `npx skills add jonhill90/skills --skill <name>`);
this repository declares SHA pins and rosters names rather than vendoring a `skills/` tree.
Behavioral evals live in the private `jonhill90/agent-evals` repository.

## Documentation

| Kind | Entry |
|---|---|
| Docs map | [docs/README.md](docs/README.md) |
| Product & technical spec | [docs/PRD.md](docs/PRD.md) · [docs/SPEC.md](docs/SPEC.md) |
| Architecture decisions (MADR 4) | [docs/decisions/README.md](docs/decisions/README.md) |
| Repository standards | [docs/standards/README.md](docs/standards/README.md) |
| System & sync reference | [docs/reference/README.md](docs/reference/README.md) |
| Operational runbooks | [docs/runbooks/README.md](docs/runbooks/README.md) |
| Contribution rules for agents | [AGENTS.md](AGENTS.md) |
