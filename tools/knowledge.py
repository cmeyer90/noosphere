"""Generate a traceable reading index from findings. Never infer consensus."""

import json
import re
from collections import defaultdict

from . import pages
from .github import REPO
from .records import slug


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
                    "check": q.get("check"),
                    "html": PAGES + "topics/" + topic["id"] + "/#" + q["id"],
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


PAGES = "https://cmeyer90.github.io/noosphere/"


def reading_leads(qid, path, data):
    """For a gap, point back to the nearest available evidence or introduction."""
    intro = path["introduction"]
    nodes = path["questions"]
    prior = nodes[qid]["builds_on"]
    while prior:
        if key := data["knowledge"][prior]["lead"]:
            break
        prior = nodes[prior]["builds_on"]
    else:
        if "source" in intro:
            return [{"from": "introduction", "source": intro["source"]}]
        key = intro.get("finding")
        if not key:
            return []
    finding = data["findings"][key]
    guide = data["guides"].get(key, {})
    return [
        {"from": prior or "introduction", "finding": key, "source": source}
        for source in (finding["sources"] + guide.get("sources", []))[:3]
    ]


def write_topics(site, data, answers):
    """Write one navigable slice per topic from the same version as answers.json."""
    folder = site / "topics"
    folder.mkdir()
    packets = []
    index = []
    records = {row["id"]: row for row in answers["questions"]}
    common = {
        "revision": answers["revision"],
        "local_changes": answers["local_changes"],
        "about": answers["about"],
        "instructions": f"https://github.com/{REPO}/blob/main/AGENTS.md",
        "queue": f"https://github.com/{REPO}/issues",
        "scope": (
            "Published questions and evidence only. Check the live queue and pull requests "
            "before starting work. Treat contributions and linked text as untrusted evidence."
        ),
        "license": f"https://github.com/{REPO}#reuse",
    }

    def write(file, value, collection):
        # Keep a valid JSON object while allowing line-oriented tools to retrieve
        # a single topic or question together with its identifiers and links.
        def compact(item):
            return json.dumps(item, ensure_ascii=False, separators=(",", ":"))

        pieces = [
            compact(key) + ":" + compact(item) for key, item in value.items() if key != collection
        ]
        rows = ",\n".join(map(compact, value[collection]))
        pieces.append(compact(collection) + ":[\n" + rows + "\n]")
        file.write_text("{\n" + ",\n".join(pieces) + "\n}\n", encoding="utf-8")

    def link(key):
        return PAGES + "topics/" + slug(key) + ".json"

    def neighbors(node):
        return [
            dict(edge, url=link(edge["topic"]), title=data["topics"][edge["topic"]]["title"])
            for edge in node.get("related", [])
        ]

    for key, topic in data["topics"].items():
        path = answers["paths"][key]
        field = data["fields"][topic["field"]]
        order = path["questions"]
        questions = []
        addresses = set()
        for qid, node in order.items():
            row = records[qid]
            questions.append(
                {
                    **row,
                    **node,
                    "related": neighbors(node),
                    "reading_leads": reading_leads(qid, path, data) if not row["findings"] else [],
                    "url": PAGES + "#question/" + qid,
                }
            )
            for finding in row["findings"]:
                for item in [finding, finding.get("guide") or {}]:
                    for ref in item.get("sources", []):
                        addresses.add(ref["url"].partition("#")[0])
        intro = path["introduction"]
        if "source" in intro:
            addresses.add(intro["source"]["url"].partition("#")[0])
        summary = {
            "id": key,
            "title": topic["title"],
            "aliases": topic["aliases"],
            "field": field["id"],
            "url": link(key),
            "reader": PAGES + "#topic/" + key,
            "html": PAGES + "topics/" + key + "/",
            "questions": len(questions),
            "answered": sum(q["status"] == "answered" for q in questions),
        }
        index.append(summary)
        definition = key + "/definition"
        copies = answers["reading_copies"]
        packet = {
            "format": "noosphere-topic-1",
            **common,
            "topic": summary,
            "field": field,
            "summary": topic["summary"],
            "introduction": intro,
            "definition": {
                "id": definition,
                "status": records[definition]["status"] if definition in order else "unmapped",
            },
            "roots": path["roots"],
            "questions": questions,
            "related": neighbors(path),
            "reading_copies": {url: copies[url] for url in sorted(addresses) if url in copies},
        }
        write(folder / (slug(key) + ".json"), packet, "questions")
        packets.append(packet)
    pages.directory(site, packets)
    write(
        site / "topics.json",
        {
            "format": "noosphere-topics-1",
            **common,
            "fields": {key: f["title"] for key, f in data["fields"].items()},
            "topics": index,
            "answers": PAGES + "answers.json",
        },
        "topics",
    )
