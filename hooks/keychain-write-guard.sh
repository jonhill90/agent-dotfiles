#!/bin/bash
# PreToolUse guard: keep the macOS Keychain strictly read-only.
#
# Rule: agents must never add, update, delete, reset, or probe credentials in
# the macOS Keychain via `security`. Writing to a live Keychain item can
# overwrite its ACL and lock out sessions. Only read-only lookups such as
# `security find-generic-password` and `security show-keychain-info` are
# permitted.
#
# Parsing runs through lib/command_guard.py (`keychain`), unwrapping prefix
# wrappers (`sudo`, `env`, paths) and leading `security` global flags while
# ignoring quoted mentions, heredocs, and comments.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

RULE="credential-store-read-only"
hook_require_parsed "$RULE"

hook_command_violates "$RULE" keychain || exit 0

hook_block "$RULE" \
  "this invokes a macOS Keychain write operation. The credential store is read-only: do not add, delete, reset, or probe credentials. Use read-only lookups such as 'security find-generic-password' or 'security show-keychain-info' instead."
