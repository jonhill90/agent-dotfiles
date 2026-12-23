#!/bin/bash
# PreToolUse guard: isolate destructive tmux verbs from the operator's server.
#
# Rule: destructive tmux subcommands (`kill-server`, `kill-session`,
# `kill-window`, `respawn-pane`, `respawn-window`) must run against an isolated
# socket, never the operator's live tmux server.
#
# Required scoped form:
#   TMUX_TMPDIR=$(mktemp -d) env -u TMUX tmux kill-server
#
# Both `TMUX_TMPDIR=<dir>` and `env -u TMUX` must precede `tmux` in the same
# command so tmux cannot fall back to an inherited `$TMUX` socket. Parsing runs
# through lib/command_guard.py (`destructive`), unwrapping paths and `sudo`.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

RULE="tmux-destructive-verb-guard"
hook_require_parsed "$RULE"

hook_command_violates "$RULE" destructive || exit 0

hook_block "$RULE" \
  "a destructive tmux verb (kill-server/kill-session/kill-window/respawn-*) is not isolated with both TMUX_TMPDIR and 'env -u TMUX' in the same command. This can terminate the operator's live tmux server."
