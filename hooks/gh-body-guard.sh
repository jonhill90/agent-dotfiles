#!/bin/bash
# PreToolUse guard: prevent `gh api` body-field footguns.
#
# Rule: pass `gh api` body content via `-f body="$(cat file)"` or the typed
# file-reading form `-F body=@file` / `--field body=@file`. Never pass
# `--body-file` (unsupported by `gh api`; belongs to `gh pr create` and
# `gh issue comment`) or `-f/--raw-field body=@file` (sends the literal string
# "@file" instead of reading the file).
#
# Parsing runs through lib/command_guard.py (`gh-body`), failing closed on
# unparseable shell payloads while ignoring quoted mentions, heredocs, and
# comments.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

RULE="gh-body-guard"
hook_require_parsed "$RULE"

if hook_command_violates "$RULE" gh-body; then
  hook_block "$RULE" \
    "'gh api' has no --body-file flag (use it with 'gh issue comment' or 'gh pr create'), and '-f body=@file' sends the literal text \"@file\" because -f never reads a file. Use -f body=\"\$(cat file)\" or the typed form -F body=@file instead."
fi

exit 0
