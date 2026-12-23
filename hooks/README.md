# hooks/

Canonical, harness-agnostic guard scripts. The four `*.sh` scripts are Claude
Code `PreToolUse` Bash hooks: each reads the attempted tool call as JSON on
stdin and decides deterministically with an exit code (`0` allows, `2` blocks
and feeds stderr back to the model). This directory also holds `lib/common.sh`
and `lib/command_guard.py` (shared fail-closed parser), plus
`no-coauthor-trailer`, a global git `commit-msg` hook.

## Active Guards

| Script | Type | Rule |
|---|---|---|
| `tmux-destructive-verb-guard.sh` | Claude `PreToolUse` (`Bash`) | Destructive `tmux` verbs (`kill-server`, `kill-session`, `kill-window`, `respawn-*`) must run against an isolated socket (`TMUX_TMPDIR=... env -u TMUX tmux ...`). |
| `main-branch-guard.sh` | Claude `PreToolUse` (`Bash`) | Never `git commit` directly to `main`. Resolves every commit's real landing directory (`git -C`, preceding `cd`, or session `cwd`) and fails closed on unresolvable targets. |
| `gh-body-guard.sh` | Claude `PreToolUse` (`Bash`) | Never pass `--body-file` or `-f/--raw-field body=@file` to `gh api`; require `-f body="$(cat file)"` or typed `-F/--field body=@file`. |
| `keychain-write-guard.sh` | Claude `PreToolUse` (`Bash`) | macOS Keychain (`security`) is strictly read-only; block all mutating subcommands and mutating flags (`-s`, `-d`, `-e`, `write`, `remove`, `reset`). |
| `no-coauthor-trailer` | Global git `commit-msg` hook | Refuse commits carrying a `Co-Authored-By:` trailer; installed via `git config --global core.hooksPath` by `scripts/sync.py`. |

## Fail-Closed Shared Parser (`lib/command_guard.py`)

All four Bash guards parse payloads through `lib/command_guard.py` (sourced via
`lib/common.sh`):

- Quoted text, heredoc bodies (quoted delimiters), and shell comments are never
  treated as executed commands.
- Prefix wrappers (`sudo`, `env`, `command`, `exec`, `nohup`) and path-qualified
  binaries (`/usr/bin/git`, `/usr/bin/security`, etc.) are unwrapped through
  their option grammars (`sudo -h <host>` fails closed).
- Unparseable syntax or a program named through shell expansion (`"$PYTHON"`,
  `$(which git)`) fails closed across the whole payload on every guard — name
  the executable literally or run the clause in its own Bash call.

## Wiring & Verification

- `settings/claude/settings.json` declares the four `PreToolUse` Bash hooks
  with repo-relative `hooks/<script>.sh` paths; `scripts/sync.py`'s
  `resolve_hook_commands()` rewrites them to absolute paths when merging into
  `~/.claude/settings.json`.
- `scripts/sync.py` installs `hooks/no-coauthor-trailer` to
  `~/.git-hooks/commit-msg` and configures `git config --global core.hooksPath`
  (without clobbering a custom `core.hooksPath`).
- Verify all guards offline with `python3 -m unittest tests/test_hooks.py tests/test_sync_git_hooks.py -v`.
