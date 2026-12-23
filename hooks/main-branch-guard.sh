#!/bin/bash
# PreToolUse guard: block direct `git commit` calls targeting `main`.
#
# Rule: work in a feature branch or isolated worktree with a type prefix
# (`docs/`, `feat/`, `fix/`, `chore/`, `refactor/`) and merge via PR.
#
# Target resolution runs through lib/command_guard.py (`main-targets`): every
# `git commit` in the Bash payload is resolved to its actual landing directory
# from `git -C <path>`, preceding `cd` in the same shell scope, or the session
# `cwd` as fallback. Any unresolvable target (`$VAR`, `$(...)`, `cd -`, globs,
# `pushd`, `--git-dir`/`--work-tree`, missing directory, or unreadable branch)
# fails closed with exit 2.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

RULE="main-branch-guard"
hook_require_parsed "$RULE"

# Only in scope for an actual `git commit` invocation (excluding `--dry-run`).
hook_command_violates "$RULE" main || exit 0

SESSION_CWD="$(printf '%s' "$HOOK_STDIN" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    print("")
    sys.exit(0)
print(data.get("cwd", "") or "")
' 2>/dev/null)"
[ -n "$SESSION_CWD" ] || SESSION_CWD="$PWD"

TARGETS="$(python3 "$SCRIPT_DIR/lib/command_guard.py" main-targets <<<"$HOOK_COMMAND" 2>/dev/null)"
STATUS=$?
if [ "$STATUS" -ne 10 ]; then
  hook_block "$RULE" \
    "could not resolve where this commit would land from the command text -- refusing rather than guessing."
fi

while IFS=$'\t' read -r kind value; do
  [ -n "$kind" ] || continue
  if [ "$kind" = "UNRESOLVED" ]; then
    hook_block "$RULE" \
      "could not resolve where this commit would land: $value -- refusing rather than guessing. Name the directory literally (git -C <path> commit, or cd <path> && git commit)."
  fi
  target="$value"
  # Expand a literal leading tilde emitted for `cd ~` / `cd ~/x`.
  # shellcheck disable=SC2088
  case "$target" in
    ".") target="$SESSION_CWD" ;;
    "~") target="$HOME" ;;
    "~/"*) target="$HOME/${target#\~/}" ;;
    /*) ;;
    *) target="$SESSION_CWD/$target" ;;
  esac
  if [ ! -d "$target" ]; then
    hook_block "$RULE" \
      "the directory this commit would land in does not exist ('$target'); a cd there would fail and the commit would land somewhere else -- refusing rather than guessing."
  fi
  BRANCH="$(git -C "$target" rev-parse --abbrev-ref HEAD 2>/dev/null)"
  if [ -z "$BRANCH" ]; then
    hook_block "$RULE" \
      "could not determine the current branch in '$target' to confirm this commit is not landing on main -- refusing rather than guessing."
  fi
  # Detached HEAD ("HEAD") is allowed for rebases/tag checkouts; block `main`.
  if [ "$BRANCH" = "main" ]; then
    hook_block "$RULE" \
      "this would commit directly to 'main' (in '$target'). Create a branch or isolated worktree with a type prefix (docs/, feat/, fix/, chore/, refactor/) and open a PR instead."
  fi
done <<<"$TARGETS"

exit 0
