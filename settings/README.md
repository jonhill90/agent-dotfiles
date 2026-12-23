# settings/

Sync-managed configuration fragments. `scripts/sync.py apply` merges them into
each harness's live config, tracking managed keys in
`~/.agent-dotfiles/state.json` so `sync.py remove` can undo only what it wrote.

| File | Merged into | Contents |
|---|---|---|
| `claude/settings.json` | `~/.claude/settings.json` | Managed plugin roster (desktop browser plugins omitted on `--profile jumpbox`), hook wiring, workflow preferences (`alwaysThinkingEnabled`, `effortLevel`) — permission allowlists and model selection stay machine-local |
| `pi/settings.json` | `~/.pi/agent/settings.json` | Currently empty on disk; `sync.py` injects a `skills` denylist at merge time to enforce Pi's resolved skill roster |
| `mcp/servers.json` | `~/.claude.json`, `~/.codex/config.toml`, `~/.copilot/mcp-config.json` | Public-safe declared MCP servers (no local paths or secrets) |
| `copilot/settings.json` | `~/.copilot/settings.json` (when `~/.copilot` exists) | Currently empty on disk; `sync.py` injects `disabledSkills` at merge time for roster enforcement |
| `default-skills.txt` | (parsed by `sync.py`) | Shared + per-harness default skill lists, plus a `[benched]` section of authored-but-not-rostered skills |

Rules:

- Fragments are **merge patches**, not full files: only managed keys
  appear here; unmanaged keys and foreign hooks in live configs are never
  touched.
- **No secrets or private endpoints.** Auth rides environment variables
  (`${VAR}` form) or the OS keychain; `sync.py doctor` reports missing
  variables. Private or self-hosted MCP servers (such as a personal `hub-mcp`
  endpoint) belong in machine-local harness config rather than this public
  repository.
- Machine-local values belong in untracked local overrides (`~/.zshrc.local`,
  harness local settings), never in this directory.

## Environment variables

Machine-local, set in the shell profile (secrets in an untracked
`~/.zshrc.local`, sourced from `~/.zshrc`):

| Variable | Used by | Purpose |
|---|---|---|
| `CONTEXT7_API_KEY` | context7 MCP server | Library documentation API |
