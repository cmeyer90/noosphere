"""Generate a traceable reading index from findings. Never infer consensus."""

import re
from collections import defaultdict

from .github import REPO


def outcome(findings):
    if not findings:
        return "open", None
    # A new challenge reopens a settled question. Neither votes nor date order
    # can select an answer. Only an explicit verification of a correction can.
    resolved = set()
    for record in findings:
        if not record.get("resolves"):
            continue
        target = record["responds_to"]
        if all(
            f["id"] in record["resolves"]
            or (f["kind"] == "verification" and f["responds_to"] == target)
            for f in findings
        ):
            resolved.add(target)
    if len(resolved) == 1:
        return "answered", next(f for f in findings if f["id"] in resolved)
    if any(
        f["kind"] in {"correction", "disagreement"}
        or (f["kind"] in {"negative", "inconclusive"} and f.get("responds_to"))
        for f in findings
    ):
        return "contested", None
    candidates = [
        f for f in findings if f["kind"] not in {"verification", "negative", "inconclusive"}
    ]
    if not candidates:
        return "inconclusive", None
    if len(candidates) > 1:
        return "multiple", None
    return "answered", candidates[0]


def index(data):
    """One entry per question, including gaps and competing answers."""
    grouped = defaultdict(list)
    for finding in data["findings"].values():
        grouped[finding["question"]].append(finding)
    rows = {}
    for topic in data["topics"].values():
        for q in topic["questions"]:
            records = grouped[q["id"]]
            status, lead = outcome(records)
            guide = data["guides"].get(lead["id"], {}) if lead else {}
            rows[q["id"]] = {
                "status": status,
                "answer": guide.get("answer") or lead["claim"] if lead else None,
                "lead": lead["id"] if lead else None,
                "findings": [f["id"] for f in records],
            }
    return rows


def permalink(group, key, history):
    sha = history.get("sha", "")
    if not history.get("local") and isinstance(sha, str) and re.fullmatch("[0-9a-f]{40}", sha):
        return f"https://github.com/{REPO}/blob/{sha}/data/{group}/{key}.json"
    return None


def export(data):
    """A self-contained JSON view for readers and agents, generated with Pages."""
    entries = []
    for topic in data["topics"].values():
        for q in topic["questions"]:
            entry = data["knowledge"][q["id"]]
            records = []
            for key in entry["findings"]:
                f = data["findings"][key]
                guide = data["guides"].get(key)
                history = data["github"]["provenance"].get(key, {})
                records.append(
                    {
                        **f,
                        "guide": guide,
                        "provenance": data["github"]["provenance"].get(key),
                        "url": f"https://github.com/{REPO}/blob/main/data/findings/{key}.json",
                        "permalink": permalink("findings", key, history),
                        "guide_permalink": permalink("guides", key, history.get("guide", history))
                        if guide
                        else None,
                    }
                )
            entries.append(
                {
                    "id": q["id"],
                    "field": data["fields"][topic["field"]]["title"],
                    "topic": topic["title"],
                    "question": q["text"],
                    **entry,
                    "findings": records,
                }
            )
    return {
        "format": "noosphere-answers-1",
        "revision": data["github"]["commits"][0]["sha"],
        "local_changes": data["github"].get("local_changes", False),
        "about": "AI approval and human reviewers appear separately in each finding’s provenance. Open, contested, inconclusive and multiple-result questions have no single answer.",
        "reading_copies": data.get("reading_copies", {}),
        "paths": data.get("paths", {}),
        "questions": entries,
    }
