"""MCP server projection into Claude Code, Copilot, and Codex."""

from __future__ import annotations

import json
import re
from pathlib import Path

from sync_constants import (
    ABSENT,
    CODEX_MCP_BEGIN,
    CODEX_MCP_END,
    CODEX_SKILLS_BEGIN,
    CODEX_SKILLS_END,
)
from sync_skills import codex_disabled_skills
from sync_util import deep_merge


class McpMixin:
    def mcp_fragment_file(self) -> Path:
        return self.repo / "settings" / "mcp" / "servers.json"

    def declared_mcp_servers(self) -> dict:
        fragment_file = self.mcp_fragment_file()
        if not fragment_file.is_file():
            return {}
        return json.loads(fragment_file.read_text(encoding="utf-8")).get(
            "mcpServers", {}
        )

    def _merge_mcp_json(self, live_path: Path, dry_run: bool = False) -> None:
        """Merge declared servers into a JSON file with a top-level mcpServers key."""
        servers = self.declared_mcp_servers()
        if not servers:
            return
        if dry_run:
            print(f"[dry-run] merge MCP servers -> {live_path}")
            return
        live = {}
        if live_path.is_file():
            live = json.loads(live_path.read_text(encoding="utf-8"))

        previous = self.state.setdefault("mcp", {}).setdefault(str(live_path), {})
        live_servers = live.get("mcpServers", {})
        for name in servers:
            if name not in previous:
                previous[name] = live_servers.get(name, ABSENT)

        live["mcpServers"] = deep_merge(live_servers, servers)
        live_path.write_text(
            json.dumps(live, indent=2) + "\n", encoding="utf-8"
        )

    def merge_mcp(self, dry_run: bool = False) -> None:
        """Project declared MCP servers into Claude Code user scope (~/.claude.json)."""
        self._merge_mcp_json(self.home / ".claude.json", dry_run=dry_run)

    def merge_copilot_mcp(self, dry_run: bool = False) -> None:
        """Project declared MCP servers into ~/.copilot/mcp-config.json when present."""
        if not (self.home / ".copilot").is_dir():
            return
        self._merge_mcp_json(
            self.home / ".copilot" / "mcp-config.json", dry_run=dry_run
        )

    @staticmethod
    def _strip_codex_block(text: str) -> str:
        pattern = re.compile(
            r"\n*"
            + re.escape(CODEX_MCP_BEGIN)
            + r".*?"
            + re.escape(CODEX_MCP_END)
            + r"\n?",
            re.S,
        )
        return pattern.sub("", text)

    def merge_codex_mcp(self, dry_run: bool = False) -> None:
        """Render declared MCP servers as a marker-delimited block in
        ~/.codex/config.toml. Servers already defined outside the block are
        skipped."""
        config = self.home / ".codex" / "config.toml"
        if not config.parent.is_dir():
            return
        servers = self.declared_mcp_servers()
        if dry_run:
            if servers:
                print(f"[dry-run] merge Codex MCP servers -> {config}")
            return
        text = config.read_text(encoding="utf-8") if config.is_file() else ""
        base = self._strip_codex_block(text)

        lines: list[str] = []
        for name, spec in servers.items():
            if f"[mcp_servers.{name}]" in base:
                print(f"[skip] codex mcp: {name} defined outside managed block")
                continue
            lines.append(f"[mcp_servers.{name}]")
            if "url" in spec:
                lines.append(f'url = "{spec["url"]}"')
            if "command" in spec:
                lines.append(f"command = {json.dumps(spec['command'])}")
                if spec.get("args"):
                    lines.append(f"args = {json.dumps(list(spec['args']))}")
            auth = spec.get("headers", {}).get("Authorization", "")
            match = re.fullmatch(r"Bearer \$\{(\w+)\}", auth)
            if match:
                lines.append(f'bearer_token_env_var = "{match.group(1)}"')
            lines.append("")

        if lines:
            block = "\n".join([CODEX_MCP_BEGIN, *lines[:-1], CODEX_MCP_END])
            new = (base.rstrip("\n") + "\n\n" + block + "\n").lstrip("\n")
            self.state["codex_mcp"] = str(config)
        else:
            new = base
        if new != text:
            config.write_text(new, encoding="utf-8")

    @staticmethod
    def _strip_codex_skills_block(text: str) -> str:
        pattern = re.compile(
            r"\n*"
            + re.escape(CODEX_SKILLS_BEGIN)
            + r".*?"
            + re.escape(CODEX_SKILLS_END)
            + r"\n?",
            re.S,
        )
        return pattern.sub("", text)

    def merge_codex_skills(self, dry_run: bool = False) -> None:
        """Enforce Codex's resolved roster as a managed `[[skills.config]]`
        block in ~/.codex/config.toml."""
        config = self.home / ".codex" / "config.toml"
        if not config.parent.is_dir():
            return
        disabled = codex_disabled_skills(self.repo)
        if dry_run:
            if disabled:
                print(f"[dry-run] update Codex disabled skills -> {config}")
            return
        text = config.read_text(encoding="utf-8") if config.is_file() else ""
        base = self._strip_codex_skills_block(text)

        lines: list[str] = []
        for name in disabled:
            lines.extend(["[[skills.config]]", f'name = "{name}"', "enabled = false", ""])
        if lines:
            block = "\n".join([CODEX_SKILLS_BEGIN, *lines[:-1], CODEX_SKILLS_END])
            new = (base.rstrip("\n") + "\n\n" + block + "\n").lstrip("\n")
            self.state["codex_skills"] = str(config)
        else:
            new = base
            self.state["codex_skills"] = None

        if new != text:
            config.write_text(new, encoding="utf-8")
