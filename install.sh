#!/bin/bash
# agent-dotfiles bootstrap. macOS/Linux shared core. Idempotent.
# Usage: ./install.sh [--profile mac|jumpbox] [--dry-run] [--non-interactive]
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SHELL_PROFILE="${AGENT_DOTFILES_PROFILE:-$HOME/.zshrc}"
MARKER_BEGIN="# >>> agent-dotfiles >>>"
MARKER_END="# <<< agent-dotfiles <<<"
MACHINE_PROFILE=""
DRY_RUN=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --profile)
      MACHINE_PROFILE="${2:-}"
      shift 2
      ;;
    --profile=*)
      MACHINE_PROFILE="${1#*=}"
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --non-interactive)
      # Accepted for backwards compatibility; bootstrap is non-interactive.
      shift
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Usage: ./install.sh [--profile mac|jumpbox] [--dry-run]" >&2
      exit 2
      ;;
  esac
done

if [ -z "$MACHINE_PROFILE" ]; then
  if [ "$(uname -s)" = "Darwin" ]; then
    MACHINE_PROFILE="mac"
  else
    MACHINE_PROFILE="jumpbox"
  fi
fi

step() { printf '\n[%s] %s\n' "$1" "$2"; }

step 1 "prerequisites (python3 + git)"
command -v python3 >/dev/null || { echo "ERROR: python3 is required" >&2; exit 1; }
command -v git >/dev/null || { echo "ERROR: git is required" >&2; exit 1; }
echo "  python3: $(python3 --version)"
echo "  git: $(git --version)"
echo "  profile: $MACHINE_PROFILE"

step 2 "machine-local shell environment"
if ! grep -q "$MARKER_BEGIN" "$SHELL_PROFILE" 2>/dev/null; then
  if [ "$DRY_RUN" = 1 ]; then
    echo "  [dry-run] would append profile block to $SHELL_PROFILE"
  else
    mkdir -p "$(dirname "$SHELL_PROFILE")"
    {
      echo "$MARKER_BEGIN"
      echo 'export PATH="$HOME/bin:$HOME/.local/bin:$PATH"'
      echo '[ -f ~/.zshrc.local ] && source ~/.zshrc.local  # secrets live here, untracked'
      echo "$MARKER_END"
    } >> "$SHELL_PROFILE"
    echo "  profile block written to $SHELL_PROFILE"
  fi
else
  echo "  profile block already present"
fi

step 3 "sync apply"
SYNC_ARGS=(apply --profile "$MACHINE_PROFILE")
[ "$DRY_RUN" = 1 ] && SYNC_ARGS+=(--dry-run)
python3 "$REPO_DIR/scripts/sync.py" "${SYNC_ARGS[@]}"

if [ "$DRY_RUN" = 1 ]; then
  echo
  echo "Dry run complete. Re-run without --dry-run to apply."
  exit 0
fi

step 4 "doctor"
if python3 "$REPO_DIR/scripts/sync.py" doctor --profile "$MACHINE_PROFILE"; then
  echo
  echo "Done. Open a NEW terminal (or 'source $SHELL_PROFILE') and start your harness."
else
  echo
  echo "INSTALL INCOMPLETE: doctor reported failures above." >&2
  exit 1
fi
