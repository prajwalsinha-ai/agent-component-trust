"""Find every agent component a project loads: MCP servers, skills, plugins.

An agent is only as trustworthy as the components it loads. Most projects
cannot answer "which MCP servers, skills and plugins does this agent run,
who published them, and did any of them change since we approved them?"
This module finds them.
"""

import json
import os
import re

MCP_CONFIG_NAMES = {
    ".mcp.json", "mcp.json", "claude_desktop_config.json",
    "mcp-servers.json",
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        yield dirpath, filenames


def find_mcp_servers(root):
    servers = []
    for dirpath, filenames in _walk(root):
        for name in filenames:
            if name not in MCP_CONFIG_NAMES:
                continue
            path = os.path.join(dirpath, name)
            data = _read_json(path)
            if not isinstance(data, dict):
                continue
            entries = data.get("mcpServers") or data.get("servers") or {}
            if not isinstance(entries, dict):
                continue
            for server_name, config in entries.items():
                if isinstance(config, dict):
                    servers.append({
                        "name": server_name,
                        "kind": "mcp-server",
                        "config": config,
                        "found_in": os.path.relpath(path, root),
                    })
    return servers


def find_skills(root):
    skills = []
    for dirpath, filenames in _walk(root):
        if "SKILL.md" not in filenames:
            continue
        path = os.path.join(dirpath, "SKILL.md")
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        name = os.path.basename(dirpath)
        match = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        if match:
            name = match.group(1).strip().strip("\"'")
        skills.append({
            "name": name,
            "kind": "skill",
            "config": {"path": os.path.relpath(path, root)},
            "found_in": os.path.relpath(path, root),
            "content": text,
        })
    return skills


def find_plugins(root):
    plugins = []
    for dirpath, filenames in _walk(root):
        if os.path.basename(dirpath) != ".claude-plugin":
            continue
        for name in ("plugin.json", "marketplace.json"):
            if name not in filenames:
                continue
            path = os.path.join(dirpath, name)
            data = _read_json(path)
            if not isinstance(data, dict):
                continue
            entries = data.get("plugins")
            if isinstance(entries, list):
                for entry in entries:
                    if isinstance(entry, dict) and entry.get("name"):
                        plugins.append({
                            "name": entry["name"],
                            "kind": "plugin",
                            "config": entry,
                            "found_in": os.path.relpath(path, root),
                        })
            elif data.get("name"):
                plugins.append({
                    "name": data["name"],
                    "kind": "plugin",
                    "config": data,
                    "found_in": os.path.relpath(path, root),
                })
    return plugins


def discover(root):
    """All components in a project, sorted for stable output."""
    components = find_mcp_servers(root) + find_skills(root) + find_plugins(root)
    components.sort(key=lambda c: (c["kind"], c["name"]))
    return components
