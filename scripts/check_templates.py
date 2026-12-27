#!/usr/bin/env python3
"""Check every template before it is shared. Usage: python3 scripts/check_templates.py"""

import json
import re
import sys
from pathlib import Path

SECRETS = {
    "Google key": r"AIza[0-9A-Za-z_-]{35}",
    "Google token": r"ya29\.[\w-]{20,}|GOCSPX-[\w-]{20,}",
    "Airtable token": r"\bpat[A-Za-z0-9]{14}\.[a-f0-9]{64}",
    "Meta token": r"\b(?:EAA|IGQ|IGAA)[A-Za-z0-9_-]{40,}",
    "OpenAI or Anthropic key": r"\bsk-[\w-]{20,}",
    "Slack token": r"\bxox[abprs]-[\w-]{10,}",
    "Slack webhook": r"hooks\.slack\.com/services/T\w+/B\w+/\w{20,}",
    "Discord webhook": r"discord(?:app)?\.com/api/webhooks/\d{15,}/[\w-]{50,}",
}


def check_text(text):
    # Only the kind is named, so the value does not end up in a build log
    return [f"contains a {kind}" for kind, p in SECRETS.items() if re.search(p, text)]


def check_workflow(flow):
    problems = []
    names = {n["name"] for n in flow["nodes"]}
    if len(names) != len(flow["nodes"]):
        problems.append("two nodes have the same name")
    if flow.get("pinData"):
        problems.append("contains pinData, which is real output from a run")

    for source, outputs in flow.get("connections", {}).items():
        targets = [t["node"] for kind in outputs.values() for branch in kind for t in branch or []]
        for name in {source, *targets} - names:
            problems.append(f"a connection uses a missing node: {name}")

    for node in flow["nodes"]:
        params = json.dumps(node.get("parameters", {}), ensure_ascii=False)
        if not node["type"].endswith("stickyNote"):
            for name in set(re.findall(r"\$\('([^']+)'\)", params)) - names:
                problems.append(f"{node['name']} reads a missing node: {name}")
        if re.search(r"[?&](access_token|api_key|key|token)=", params):
            problems.append(f"{node['name']} puts a key in the address")
        if node["type"] == "n8n-nodes-base.webhook" and \
                node["parameters"].get("authentication", "none") == "none":
            problems.append(f"{node['name']} accepts calls from anyone")
    return problems


def main(root):
    failed = count = 0
    for path in sorted(root.rglob("*")):
        if path.suffix not in (".json", ".md", ".csv") or ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        problems = check_text(text)
        if path.suffix == ".json":
            count += 1
            try:
                data = json.loads(text)
            except ValueError as error:
                problems.append(f"is not valid JSON: {error}")
            else:
                if isinstance(data, dict) and "nodes" in data:
                    problems += check_workflow(data)
        for problem in problems:
            failed += 1
            print(f"{path.relative_to(root)}: {problem}")
    print(f"{count} JSON files checked, {failed} problems")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(Path(__file__).resolve().parent.parent))
