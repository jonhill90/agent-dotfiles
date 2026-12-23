---
description: 'Verify external tool and API claims against primary documentation before relying on local summaries'
applyTo: 'docs/**/*.md'
---

# Reference Freshness

Local documentation summarizes external harnesses, CLIs, and APIs at a point in
time and can drift as upstream tools evolve.

## Before Relying on Local Summaries

1. Check current primary documentation (official docs, CLI `--help`, or MCP tools such as `context7`, `microsoft-learn`, and `deepwiki`).
2. When a local summary contradicts the live primary source or observed CLI behavior, trust the primary source and update the local reference doc.
3. Never assume an old config path, flag, or harness schema still matches current releases without checking.
