#!/usr/bin/env python3
"""agent-component-trust: know what your agent loads, and whether it changed.

  python3 trust_scan.py scan [path]      list components and findings
  python3 trust_scan.py approve [path]   record current set as approved
  python3 trust_scan.py check [path]     fail if anything is new or changed

Exit codes: 0 clean, 1 findings or unapproved changes, 2 usage error.
Add --json to any command for machine-readable output.
"""

import json
import os
import sys

from discover import discover
from trust import approve, check, compare, is_pinned, publisher_of


def report(root):
    components = discover(root)
    rows = []
    for component in components:
        rows.append({
            "name": component["name"],
            "kind": component["kind"],
            "publisher": publisher_of(component),
            "pinned": is_pinned(component),
            "found_in": component["found_in"],
            "findings": [{"severity": s, "message": m}
                         for s, m in check(component)],
        })
    return components, rows


def main(argv):
    args = [a for a in argv if a != "--json"]
    as_json = "--json" in argv
    if len(args) < 2 or args[1] not in ("scan", "approve", "check"):
        print(__doc__.strip())
        return 2
    command = args[1]
    root = args[2] if len(args) > 2 else "."
    if not os.path.isdir(root):
        print("not a directory:", root)
        return 2

    components, rows = report(root)

    if command == "approve":
        lock = approve(root, components)
        if as_json:
            print(json.dumps({"approved": sorted(lock)}, indent=2))
        else:
            print("Approved %d component(s), wrote agent-trust.lock.json."
                  % len(lock))
            print("Review that file in your next pull request.")
        return 0

    if command == "check":
        diff = compare(root, components)
        bad = diff["new"] + diff["changed"]
        if as_json:
            print(json.dumps(diff, indent=2))
        else:
            for key in diff["new"]:
                print("NEW      ", key, "(not approved)")
            for key in diff["changed"]:
                print("CHANGED  ", key, "(hash differs from approval)")
            for key in diff["removed"]:
                print("REMOVED  ", key)
            print("%d approved, %d new, %d changed, %d removed."
                  % (len(diff["approved"]), len(diff["new"]),
                     len(diff["changed"]), len(diff["removed"])))
        return 1 if bad else 0

    # scan
    findings = sum(len(r["findings"]) for r in rows)
    if as_json:
        print(json.dumps({"components": rows}, indent=2))
    else:
        if not rows:
            print("No MCP servers, skills or plugins found under", root)
        for row in rows:
            pin = "pinned" if row["pinned"] else "unpinned"
            print("%s %s  publisher=%s  %s  (%s)"
                  % (row["kind"], row["name"], row["publisher"], pin,
                     row["found_in"]))
            for finding in row["findings"]:
                print("  [%s] %s" % (finding["severity"], finding["message"]))
        print("%d component(s), %d finding(s)." % (len(rows), findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
