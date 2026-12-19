"""Trust checks and the approvals lockfile.

Scan finds components. Trust answers three questions about each one:
who published it, is it pinned to an exact version, and does it still
match what a human approved? Approvals live in agent-trust.lock.json,
which a team reviews in a pull request like any other lockfile.
"""

import hashlib
import json
import os
import re

LOCK_NAME = "agent-trust.lock.json"

VERSION_PIN = re.compile(r"@\d+\.\d+\.\d+")
GIT_SHA = re.compile(r"\b[0-9a-f]{40}\b")
NPM_PACKAGE = re.compile(r"(@[\w.-]+/[\w.-]+|[\w.-]+)(?:@([\w.+-]+))?$")
RISKY_PATTERNS = [
    (re.compile(r"curl[^|]*\|\s*(sh|bash)"), "pipes a download straight into a shell"),
    (re.compile(r"wget[^|]*\|\s*(sh|bash)"), "pipes a download straight into a shell"),
    (re.compile(r"\brm\s+-rf\b"), "contains rm -rf"),
    (re.compile(r"chmod\s+\+x"), "makes a downloaded file executable"),
]


def component_hash(component):
    """Stable hash of what would actually load."""
    if component.get("content") is not None:
        payload = component["content"]
    else:
        payload = json.dumps(component["config"], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def _command_line(config):
    parts = [str(config.get("command", ""))]
    parts += [str(a) for a in config.get("args", [])]
    return " ".join(parts).strip()


def publisher_of(component):
    """Best-effort publisher: npm scope, GitHub owner, host, or local."""
    config = component["config"]
    text = _command_line(config) + " " + str(config.get("url", ""))
    text += " " + str(config.get("source", ""))
    match = re.search(r"github\.com[/:]([\w.-]+)/", text)
    if match:
        return "github:" + match.group(1)
    match = re.search(r"(@[\w.-]+)/[\w.-]+", text)
    if match:
        return "npm:" + match.group(1)
    match = re.search(r"https?://([\w.-]+)", text)
    if match:
        return "host:" + match.group(1)
    if component["kind"] in ("skill", "plugin") or config.get("path"):
        return "local"
    return "unknown"


def is_pinned(component):
    """Pinned means an exact version or commit, not latest and not bare."""
    config = component["config"]
    text = _command_line(config) + " " + str(config.get("url", ""))
    text += " " + str(config.get("source", "")) + " " + str(config.get("version", ""))
    if VERSION_PIN.search(text) or GIT_SHA.search(text):
        return True
    if re.fullmatch(r"\d+\.\d+\.\d+", str(config.get("version", ""))):
        return True
    return False


def check(component):
    """Findings for one component, worst first."""
    findings = []
    config = component["config"]
    command = _command_line(config)
    url = str(config.get("url", ""))

    for pattern, why in RISKY_PATTERNS:
        if pattern.search(command):
            findings.append(("high", "risky command: " + why))
    if url.startswith("http://"):
        findings.append(("high", "remote server over plain http, not https"))
    if publisher_of(component) == "unknown":
        findings.append(("medium", "publisher unknown, cannot tell who made this"))
    if component["kind"] == "mcp-server" and not is_pinned(component):
        findings.append(("medium", "not pinned to an exact version, "
                                   "an update can change it silently"))
    if re.search(r"\bnpx\s+(-y|--yes)\b", command) and not is_pinned(component):
        findings.append(("medium", "npx -y auto-installs unpinned code at run time"))
    return findings


def load_lock(root):
    path = os.path.join(root, LOCK_NAME)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def approve(root, components):
    """Record the current components as approved. Returns the lock dict."""
    lock = {}
    for component in components:
        key = component["kind"] + ":" + component["name"]
        lock[key] = {
            "hash": component_hash(component),
            "publisher": publisher_of(component),
            "pinned": is_pinned(component),
            "found_in": component["found_in"],
        }
    with open(os.path.join(root, LOCK_NAME), "w", encoding="utf-8") as f:
        json.dump(lock, f, indent=2, sort_keys=True)
        f.write("\n")
    return lock


def compare(root, components):
    """Diff current components against approvals.

    Returns dict with new, changed, removed lists of component keys.
    """
    lock = load_lock(root)
    current = {}
    for component in components:
        key = component["kind"] + ":" + component["name"]
        current[key] = component_hash(component)
    return {
        "new": sorted(k for k in current if k not in lock),
        "changed": sorted(k for k in current
                          if k in lock and lock[k].get("hash") != current[k]),
        "removed": sorted(k for k in lock if k not in current),
        "approved": sorted(k for k in current
                           if k in lock and lock[k].get("hash") == current[k]),
    }
