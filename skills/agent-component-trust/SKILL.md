---
name: agent-component-trust
description: Scan a project for the MCP servers, skills and plugins an agent loads, check publishers and version pinning, and verify nothing changed since approval. Use before trusting a project's agent setup, when reviewing a change that adds a component, or in CI.
---

# Agent component trust

Run from the agent-component-trust repo:

```
python3 trust_scan.py scan <project>
python3 trust_scan.py check <project>
```

Report every component with its publisher and pinning, and every finding with its severity. A new or changed component since approval is a stop-and-ask, not a detail: show what changed and let the human approve it with `approve` after review. Never approve on the user's behalf without them seeing the scan first.
