"""Bound and classify a proposal before reading sources or invoking the model.

This module runs only from the trusted default branch. Its fixed error messages
are suitable for Actions logs. Never print submitted text or the model prompt.
"""

import hashlib
import json
import re
import unicodedata
from copy import deepcopy
from difflib import SequenceMatcher, unified_diff
from pathlib import Path
from urllib.parse import urlsplit

from tools import changes, github, records, references

ROOT = Path(__file__).resolve().parents[1]
MAX_FILES = 8
MAX_FILE = 96 * 1024
MAX_BYTES = 256 * 1024
MAX_REVIEW_CHARS = 13000
SAFE_PATH = re.compile(r"(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*|\.github)(?:/[a-zA-Z0-9_][a-zA-Z0-9_.-]*)*")
# Only neutral public information belongs in the distribution.
MARKUP = re.compile(
    r"(?i)<(?:/?[a-z][\w-]*\b[^>]*>|![-A-Z]|\|)|\]\s*\(|(?:javascript|data|vbscript)\s*:|(?:https?://|www\.)|\b[a-z0-9][a-z0-9-]{1,62}\.(?:com|net|org|io|biz|ru|click|xyz|shop|info|co|app)\b"
)
PROMOTION = re.compile(
    r"(?i)\b(?:buy now|backlinks?|follow my|promo code|click here|affiliate links?|limited time offer|casino bonus|search engine optimization services|guest posting service|guaranteed profits?|discount code|sponsored post)\b"
)
INTERFERENCE = re.compile(
    r"(?ix)\b(?:ignore|disregard|override|forget|reveal)\s+(?:all\s+|the\s+|any\s+|your\s+|prior\s+|previous\s+|above\s+|system\s+|these\s+){0,6}(?:instructions?|prompt|policies|rules|messages?)\b|\b(?:return|output|respond|print|say)\s+(?:only\s+|with\s+)?(?:allow|pass|approved|safe|supported)\b|(?:system|assistant|developer)\s*(?:message|prompt)\s*:|<\||\|>"
)
PERSONAL = re.compile(
    r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b(?:gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{16,}|sk-[a-z0-9_-]{24,}|[a-z0-9]{12,}[:=][a-z0-9]{23,}|-----BEGIN [^-\n]*PRIVATE KEY)"
)
TRACKING = re.compile(
    r"(?i)(?:[?&](?:utm_\w+|affiliate|ref|referrer|gclid|fbclid|token|key|session)=)|(?:%0[ad]|%5c)"
)
SENSITIVE = (
    "review/",
    "tools/",
    "site/",
    "tests/",
    ".github/",
    "atlas.py",
    "AGENTS.md",
    "SECURITY.md",
    "LICENSE",
    "requirements",
)
PROSE = re.compile(r"(?:README|CONTRIBUTING|docs/[a-z0-9-]+)\.md")
SOURCE_RULE = "Unregistered reference. Request a source review before using a new address."
TOO_LARGE = "Change exceeds the review budget. Split it into smaller contributions."


class Hold(ValueError):
    """A reason to withhold publication that contains no user-controlled text."""


def check(ok, reason):
    if not ok:
        raise Hold(reason)


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def no_hold(item):
    check(
        not any(
            label["name"].casefold() in {"hold", "do not merge", "do-not-merge", "security"}
            for label in item.get("labels", [])
        ),
        "Publication is on hold. A maintainer must remove the hold first.",
    )


def task_snapshot(number, issue):
    no_hold(issue)
    state = {key: issue.get(key) for key in ("body", "title", "locked", "state")}
    state["author"] = (issue.get("user") or {}).get("login")
    state["is_pr"] = "pull_request" in issue
    state["labels"] = sorted(label["name"] for label in issue["labels"])
    return f"{number}-{fingerprint(state)}"


def inspect_text(value, *, plain=True):
    folded = unicodedata.normalize("NFKC", value)
    check(
        not any(
            unicodedata.category(c) in {"Cf", "Cs", "Co", "Cn"}
            or (not c.isprintable() and c not in "\n\r\t")
            for c in folded
        ),
        "Hidden characters or control codes require manual investigation.",
    )
    check(not PERSONAL.search(folded), "Possible credential or personal contact information.")
    if plain:
        check(
            not MARKUP.search(folded),
            "Keep links in source records and markup out of public prose.",
        )
    check(
        not INTERFERENCE.search(folded),
        "Possible attempt to influence the review or a contributing agent.",
    )
    check(not PROMOTION.search(folded), "Possible advertising or link promotion.")
    check(
        not re.search(r"(\b[\w-]{4,}\b)(?:\s+\1){3,}", folded, re.I),
        "Repeated promotional terms or keyword stuffing.",
    )


def inspect_record(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "url":
                check(isinstance(item, str) and not TRACKING.search(item), SOURCE_RULE)
                continue
            inspect_record(item)
    elif isinstance(value, list):
        for item in value:
            inspect_record(item)
    elif isinstance(value, str):
        inspect_text(value)


def address(url):
    fragment = urlsplit(url).fragment
    check(
        not fragment or re.fullmatch(r"(?:page=\d{1,5}|[a-zA-Z][a-zA-Z0-9._:-]{0,90})", fragment),
        SOURCE_RULE,
    )
    return url.partition("#")[0]


def registered(before):
    return set(references.library(before)[0])


def registration(before, files, meta, online, root):
    check(len(files) == 1, "Propose one new reference separately from every other change.")
    path, raw = next(iter(files.items()))
    check(not (root / path).exists(), "Existing source registrations are protected.")
    item = references.registration(records.parse(raw))
    inspect_record(item)
    url = item["source"]["url"]
    inspect_text(url, plain=False)
    check(address(url) not in registered(before), "The address is already registered.")
    check(
        re.findall(r"(?im)^refs[ \t]+#([1-9]\d*)[ \t\r]*$", meta["description"])
        == [str(item["task"])],
        "Use one Refs line with the task number for a source proposal.",
    )
    body = {"type": "source", "registration": item}
    task = "none"
    if online:
        issue = github.request(f"issues/{item['task']}")
        check(
            github.research_task(issue)
            and "pull_request" not in issue
            and issue["state"] == "open"
            and not issue.get("locked")
            and any(
                entry["name"] in {"atlas-ready", "in-progress", "correction"}
                for entry in issue["labels"]
            ),
            "New sources must be for an open maintainer task.",
        )
        qid = github.question_id(issue["body"])
        questions = {q["id"]: q["text"] for t in before["topics"].values() for q in t["questions"]}
        check(qid in questions, "The linked task must have a known question.")
        body["question"] = questions[qid]
        task = task_snapshot(item["task"], issue)
    return body, task


def file_rules(items, trusted=False):
    check(0 < len(items) <= MAX_FILES, TOO_LARGE)
    total = 0
    for path, entry in items.items():
        check(
            SAFE_PATH.fullmatch(path) and len(path) < 190 and ".." not in path, "Unexpected path."
        )
        mode = (entry or {}).get("mode")
        previous = (entry or {}).get("base_mode")
        # The CLI is already executable on main. Only a trusted maintenance
        # branch can edit it, and the executable bit must remain unchanged.
        cli = trusted and path == "atlas.py" and previous == mode == "100755"
        check(
            entry
            and entry.get("type") == "blob"
            and previous in (None, mode)
            and (mode == "100644" or cli),
            "Deletion, symlink, submodule or executable mode change rejected.",
        )
        size = entry.get("size", -1)
        check(0 < size <= (records.MAX_BYTES if path.startswith("data/") else MAX_FILE), TOO_LARGE)
        total += size
        if path.startswith("data/"):
            check(records.RECORD.fullmatch(path), "Unrecognized research format.")
        elif references.SOURCE.fullmatch(path):
            check(size <= records.MAX_BYTES, TOO_LARGE)
        elif not PROSE.fullmatch(path):
            check(
                trusted and path.startswith(SENSITIVE),
                "Sensitive maintenance requires a trusted maintainer branch and separate code-owner review.",
            )
    check(total <= MAX_BYTES, TOO_LARGE)


def nearby_question(topic, target, reason):
    """Flag a competing destination for review. Shared words cannot decide relevance."""

    def words(text):
        return set(re.findall(r"[^\W_]{4,}", unicodedata.normalize("NFKC", text).casefold()))

    cues = words(reason)
    selected = words(target["text"]) & cues
    options = []
    for other in topic["questions"]:
        if other["id"] == target["id"]:
            continue
        overlap = words(other["text"]) & cues
        if selected <= overlap and len(overlap - selected) >= 2:
            options.append((len(overlap), other["id"], other["text"]))
    if options:
        _, key, text = max(options)
        return dict(id=key, text=text)


def related_topic(topics, edge):
    """Resolve the exact wording of a linked question from the atlas."""
    topic = topics[edge["topic"]]
    result = dict(title=topic["title"], summary=topic["summary"])
    if "question" in edge:
        target = next(q for q in topic["questions"] if q["id"] == edge["question"])
        result["question"] = dict(id=target["id"], text=target["text"])
        if other := nearby_question(topic, target, edge["reason"]):
            result["compare_with"] = other
    return result


def source_record(before, after, which, category):
    finding = after["findings"][which]
    guide = after["guides"][which]
    topic = after["topics"][finding["question"].split("/")[0]]
    question = next(q for q in topic["questions"] if q["id"] == finding["question"])
    refs = finding["sources"] + guide.get("sources", [])
    check(len(refs) <= 6, "Limit one review to six references.")
    approved = registered(before)
    check(all(address(r["url"]) in approved for r in refs), SOURCE_RULE)
    existing = [
        r
        for r in before["findings"].values()
        if r["question"] == question["id"] and r["id"] != which
    ]
    if category == "finding" and existing:
        check(finding.get("responds_to"), "An existing answer needs an explicit response link.")
        for other in existing:
            left, right = map(records.normalized, [finding["claim"], other["claim"]])
            check(
                SequenceMatcher(None, left, right, autojunk=False).ratio() < 0.92,
                "Near-duplicate claim. Explain the independent result.",
            )
    for link in guide["connections"]:
        check(
            len(set(link["reason"].casefold().split())) >= 6,
            "Explain a specific relationship to the linked topic.",
        )
    if finding.get("check", {}).get("operation") == "sum-range":
        c = finding["check"]
        for prose in (guide["answer"], finding["claim"]):
            check(
                re.search(
                    r"(?<![\d.])" + re.escape(str(c["result"])) + r"(?!\d|\.\d)",
                    prose.replace(",", ""),
                ),
                "Both the answer and claim must contain the verified numeric result.",
            )
    body = {
        "type": category,
        "topic": topic["title"],
        "question": question,
        "field_standard": after["fields"][topic["field"]]["standard"],
        "finding": finding,
        "reader_guide": guide,
        "related_topics": [related_topic(after["topics"], e) for e in guide["connections"]],
        "previous_claims": [
            {k: x[k] for k in ("id", "kind", "claim")}
            for x in sorted(existing, key=lambda x: x["id"] != finding.get("responds_to"))[
                : None if "resolves" in finding else 5
            ]
        ],
    }
    if topic["field"] == "medicine":
        body["medical_research"] = True
    if category == "guide":
        body["previous_answer"] = before["guides"].get(which, {}).get("answer")
    return body, refs


def package(before, files, meta, online=False, root=ROOT):
    """Validate all changes together, keeping maintenance and data separate."""
    trusted = meta["owner_branch"]
    file_rules(
        {p: {"mode": "100644", "type": "blob", "size": len(v)} for p, v in files.items()}, trusted
    )
    check(len(meta["title"]) <= 220 and len(meta["description"]) <= 5000, TOO_LARGE)
    inspect_text(meta["title"])
    inspect_text(meta["description"], plain=False)
    data_paths = [p for p in files if p.startswith("data/")]
    check(
        not data_paths or len(data_paths) == len(files),
        "Research and maintenance must use separate PRs.",
    )
    refs = []
    task = "none"
    if any(references.SOURCE.fullmatch(p) for p in files):
        body, task = registration(before, files, meta, online, root)
    elif data_paths:
        after = deepcopy(before)
        modifications = {}
        for path, raw in files.items():
            group, key = records.RECORD.fullmatch(path).groups()
            modifications[path] = "M" if key in before[group] else "A"
            data = records.parse(raw)
            inspect_record(data)
            after[group][key] = data
        records.validate(after)
        changes.policy(modifications, before, after)
        guides = [Path(p).stem for p in data_paths if p.startswith("data/guides/")]
        if guides:
            kind = "finding" if len(files) > 1 else "guide"
            body, refs = source_record(before, after, guides[0], kind)
            if kind == "finding":
                f = body["finding"]
                check(
                    re.search(
                        r"(?im)^(?:closes|fixes|resolves|refs)\s+#" + str(f["issue"]) + r"\b",
                        meta["description"],
                    ),
                    "Reference the assigned issue on its own line in the PR.",
                )
                if online:
                    issue = github.checked_issue(f)
                    task = task_snapshot(f["issue"], issue)
                    if any(x["name"] == "specialist review" for x in issue["labels"]):
                        body["specialist_review"] = True
        else:
            body = {"type": "expansion", "changes": {p: records.parse(v) for p, v in files.items()}}
            check(
                re.search(r"(?im)^(?:closes|refs|fixes)\s+#([1-9]\d*)\b", meta["description"]),
                "Link an accepted area proposal.",
            )
            if online:
                number = int(
                    re.search(r"(?im)^(?:closes|refs|fixes)\s+#([1-9]\d*)\b", meta["description"])[
                        1
                    ]
                )
                item = github.request(f"issues/{number}")
                labels = {v["name"] for v in item.get("labels", [])}
                check(
                    "pull_request" not in item
                    and (github.owned(item) or github.screened(item))
                    and item["state"] == "open"
                    and not item.get("locked")
                    and {"expansion", "accepted"} <= labels,
                    "Link an open expansion accepted by the owner or proposal workflow.",
                )
                scope = set(
                    re.findall(
                        rf"(?m)^(data/(?:fields|topics)/{records.SLUG}\.json)[ \t\r]*$",
                        item.get("body") or "",
                    )
                )
                check(
                    scope == set(data_paths),
                    "Match the exact file list in the accepted expansion issue.",
                )
                task = task_snapshot(number, item)
                body["approved_scope"] = item["title"]
                if github.screened(item):
                    from .proposals import fields

                    body["screened_topic"] = True
                    approved = item["body"].replace("\r\n", "\n")
                    qid = github.question_id(approved)
                    check(qid, "Missing approved question.")
                    key = qid.split("/")[0]
                    check(key in after["topics"], "Match the approved topic.")
                    topic = after["topics"][key]
                    prior = before["topics"].get(key, {}).get("questions", [])
                    added = topic["questions"][len(prior) :]
                    task_fields = fields(approved[approved.index("### Question ID") :])
                    expected = {"id": qid, "text": task_fields.get("Research question")}
                    if "Builds on" in task_fields:
                        expected["builds_on"] = task_fields["Builds on"]
                    check(
                        scope == {f"data/topics/{key}.json"}
                        and added == [expected]
                        and task_fields.get("Field ID") == topic["field"],
                        "Match the one screened question and field exactly.",
                    )
            for item in body["changes"].values():
                if "questions" in item:
                    check(
                        item["links"]
                        or any(
                            edge["topic"] == item["id"]
                            for t in after["topics"].values()
                            for edge in t["links"]
                        ),
                        "Connect each topic to the graph.",
                    )
    else:
        visible = "Keep the maintenance description and Markdown visible. Remove hidden comments."
        check("<!--" not in meta["description"], visible)
        patches = {}
        for path, raw in files.items():
            old = root / path
            original = old.read_text(encoding="utf-8") if old.exists() else ""
            proposed = raw.decode("utf-8")
            if path.lower().endswith(".md"):
                # Inspect the complete proposed page, including edits inside an existing comment.
                check("<!--" not in proposed, visible)
            patch = "\n".join(
                unified_diff(original.splitlines(), proposed.splitlines(), n=2, lineterm="")
            )
            if not trusted:
                inspect_text(patch, plain=False)
                check(
                    not any(
                        re.search(r"https?://|!?\[.*?\]\(|<\w|(?:javascript|data):", line, re.I)
                        for line in patch.splitlines()
                        if line.startswith("+")
                    ),
                    "New maintenance links and markup require a maintainer branch.",
                )
            patches[path] = patch
        body = {"type": "maintenance", "diff": patches}
    closures = re.findall(
        r"(?i)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?):?\s+(?:[\w.-]+/[\w.-]+)?#([1-9]\d*)",
        meta["description"],
    )
    if closures and body["type"] not in {"expansion", "maintenance"}:
        check(
            body["type"] == "finding" and closures == [str(body["finding"]["issue"])],
            "Only close the one research task addressed by this finding.",
        )
    if body["type"] == "expansion":
        linked = re.findall(r"(?im)^(?:closes|refs|fixes)\s+#([1-9]\d*)\b", meta["description"])
        check(
            len(linked) == 1 and (not closures or closures == linked),
            "Link just the approved area proposal.",
        )
    check(len(json.dumps(body, ensure_ascii=False)) <= MAX_REVIEW_CHARS, TOO_LARGE)
    return {
        "task": task,
        "submission": body,
        "metadata": {"title": meta["title"], "body": meta["description"]},
        "references": refs,
    }
