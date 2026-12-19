# agent-component-trust

Know what your agent loads, who published it, and whether it changed since a human approved it.

An agent is only as trustworthy as the components it loads. Most projects cannot answer three simple questions: which MCP servers, skills and plugins does this agent run, who made them, and did any of them change since we last looked? This tool answers all three, with no dependencies and no model calls.

## What it finds

- MCP servers in `.mcp.json`, `mcp.json`, `claude_desktop_config.json` and similar config files, anywhere in the project
- Skills, from `SKILL.md` files
- Plugins, from `.claude-plugin/plugin.json` and `marketplace.json`

For each component it works out the publisher (npm scope, GitHub owner, remote host, or local), whether it is pinned to an exact version, and flags the risky shapes: a remote server over plain http, a command that pipes a download into a shell, `npx -y` auto-installing unpinned code at run time, an unknown publisher.

## Use

```
python3 trust_scan.py scan path/to/project
```

```
mcp-server filesystem  publisher=npm:@modelcontextprotocol  pinned  (.mcp.json)
mcp-server quick-tools  publisher=unknown  unpinned  (.mcp.json)
  [medium] publisher unknown, cannot tell who made this
  [medium] not pinned to an exact version, an update can change it silently
  [medium] npx -y auto-installs unpinned code at run time
mcp-server remote-search  publisher=host:search.example.com  unpinned  (.mcp.json)
  [high] remote server over plain http, not https
skill deploy-helper  publisher=local  unpinned  (skills/deploy-helper/SKILL.md)
4 component(s), 5 finding(s).
```

Then approve the set you have reviewed. This writes `agent-trust.lock.json` with a hash of every component, which your team reviews in a pull request like any other lockfile:

```
python3 trust_scan.py approve path/to/project
python3 trust_scan.py check path/to/project
```

`check` fails if a component is new or its hash differs from the approval. That catches the quiet swaps: a server version bumped in config, a skill file edited to say something new, a plugin added without review. Put `check` in CI and unapproved component changes cannot merge.

Exit codes: 0 clean, 1 findings or unapproved changes, 2 usage error. `--json` on any command for machine-readable output.

## Why this exists

Registries of MCP servers, skills and plugins are appearing because the supply chain problem is real: agents load third-party code and instructions with the same trust as your own. A registry tells you what exists. This tells you what your project actually loads, and whether it is still what you approved.

## Honest limits

- Publisher detection is best-effort from the config text. A scoped npm package tells you the scope, not whether that scope is who you think it is.
- Pinning checks look for exact versions and commit hashes in the config. A pinned version can still be malicious, it just cannot change silently.
- It hashes config and skill content, not the installed package code. If `node_modules` is tampered with after install, this will not see it.
- It finds components in the project tree. Global configs in your home directory are out of scope unless you point it there.

## Tests

```
python3 -m pytest test_trust.py
```

8 tests: discovery of all three kinds, publisher and pinning, http and risky-command findings, and approve-then-change detection for servers and skills.
