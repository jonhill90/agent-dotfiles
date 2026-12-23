---
description: 'Guidelines for writing and editing reusable agent definitions'
applyTo: 'agents/**/*.md'
---

# Agent Authoring Rules

When writing or editing reusable agent markdown files under `agents/`:

## Structure

- Keep YAML frontmatter minimal and portable across coding-agent harnesses.
- Put the agent's behavioral instructions and output contract in the Markdown body.

## Required Frontmatter

- `name`: Unique lowercase kebab-case identifier matching the filename stem.
- `description`: Clear trigger statement explaining when to delegate to this agent.

## Optional Frontmatter

- `tools`: Allowlist of tools as a **YAML array** (never a comma-separated string).
- `disallowedTools`: Denylist of tools as a **YAML array**.
- `model`: Prefer `inherit` so the calling harness controls model routing.
- `skills`: Optional YAML array of skill names to preload.

```yaml
# Correct
tools:
  - Read
  - Grep
  - Glob

# Wrong
tools: Read, Grep, Glob
```

## Prompt & Scope Discipline

- Define one clear role, a concrete step-by-step workflow, and a concise output format.
- Grant least-privilege tools; keep read-only specialists read-only.
- Never embed private hostnames, personal paths, secrets, or single-vendor assumptions (`STD-0002`).
