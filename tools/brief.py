"""Find tasks and sources in read-only JSON."""

import argparse
import json
import re
import subprocess
from io import BytesIO
from zipfile import ZipFile

from tools import changes, github, knowledge, records, references
from tools.discovery import questions, requested_id, search_key
from tools.reading import local_file, outlines

BASE = f"https://github.com/{github.REPO}"
QUEUE = {"atlas-ready", "in-progress", "expansion"}
LINK = re.compile(r"(?im)^(?:closes|fixes|resolves|refs)[ \t]+#([1-9][0-9]{0,8})\b")


def section(body, title):
    match = re.search(rf"(?m)^### {title}\s+([^\n]+)", body)
    return match[1].strip() if match else ""


def tasks(data, rows, matches, subject, issue, minutes, exact=None):
    term = search_key(subject)
    requested_topic = data["topics"].get(subject.strip().lower())
    pulls = {}
    for row in rows:
        if "pull_request" in row:
            for number in set(LINK.findall(row.get("body") or "")):
                pulls.setdefault(int(number), []).append(row["number"])
    for item in rows:
        n = item["number"]
        if "pull_request" in item:
            continue
        origin = github.screened(item)
        if issue and issue not in (n, origin):
            continue
        labels = {x["name"] for x in item["labels"]}
        if not (origin or github.owned(item)) or not labels & QUEUE:
            continue
        body = item.get("body") or ""
        key = github.question_id(body)
        if not key or (exact and key != exact):
            continue
        topic = data["topics"].get(key.split("/")[0])
        expansion = "expansion" in labels
        parent = None
        if expansion:
            if requested_topic and topic is not requested_topic:
                continue
            field = section(body, "Field ID")
            text = section(body, "Research question")
            path = section(body, "Approved path")
            parent = section(body, "Builds on") or None
            if parent and (
                key.endswith("/definition")
                or not any(q["id"] == parent for q in (topic or {}).get("questions", []))
            ):
                continue
            if not (
                origin
                and field in data["fields"]
                and (not topic or topic["field"] == field)
                and not (topic and any(q["id"] == key for q in topic["questions"]))
                and path == f"data/topics/{key.split('/')[0]}.json"
            ):
                continue
            terms = [key, text, field, data["fields"][field]["title"]]
            if topic:
                terms.extend([topic["title"], *topic["aliases"]])
            if not requested_topic and not any(term in search_key(s) for s in terms):
                continue
        elif key in matches:
            field, text = topic["field"], matches[key]["text"]
        else:
            continue
        prior = github.finding_id(body)
        # Accept the same explicit budgets as the screened queue and site.
        estimate = re.fullmatch(
            r"([1-9][0-9]{0,3})[ \t]*(min(?:ute)?s?|h(?:ours?|rs?)?)",
            section(body, "Time budget"),
            re.I | re.ASCII,
        )
        duration = None
        if estimate:
            amount = int(estimate[1]) * (60 if estimate[2].lower().startswith("h") else 1)
            if amount <= 1440:
                duration = amount
        flags = []
        folded = {label.casefold() for label in labels}
        if item["locked"] or item["assignees"] or "in-progress" in folded:
            flags.append("unavailable")
        if github.HOLDS & folded:
            flags.append("hold")
        if (
            origin
            and not expansion
            and (section(body, "Research question") != text or section(body, "Field ID") != field)
        ):
            flags.append("scope_mismatch")
        if prior and data["findings"].get(prior, {}).get("question") != key:
            flags.append("invalid_target")
        if minutes and (not duration or duration > minutes):
            flags.append("over_budget" if duration else "unknown_duration")
        if n in pulls:
            flags.append("check_pull_requests")
        yield dict(
            issue=n,
            url=f"{BASE}/issues/{n}",
            question=key,
            text=text,
            field=field,
            type="expansion" if expansion else "recheck" if prior else "finding",
            responds_to=prior,
            builds_on=parent,
            proposal=origin,
            comments=item["comments"],
            specialist="specialist review" in folded or field == "medicine",
            minutes=duration,
            pull_requests=sorted(pulls.get(n, [])),
            flags=flags,
        )


def reading(data, task, registrations, paths):
    field, question = task["field"], task["question"]
    topic = question.split("/")[0]
    sources = [x["source"] for x in registrations if x["task"] == task["issue"]]
    related = {link["topic"] for link in paths.get(topic, {}).get("related", [])}
    # Follow task-specific leads with the exact recheck target, then other
    # findings on this question, before offering leads from nearby questions.
    findings = [
        (key, record)
        for key, record in data["findings"].items()
        if record["question"].startswith(topic + "/")
    ]
    findings.sort(
        key=lambda item: (item[1]["question"] != question, item[0] != task["responds_to"])
    )
    for key, record in findings:
        sources.extend(record["sources"])
        sources.extend(data["guides"].get(key, {}).get("sources", []))
    return dict(
        standard=data["fields"][field]["standard"],
        topic_path=f"data/topics/{topic}.json",
        related_topics=sorted(related),
        starting_sources=list(references.distinct_locations(sources)),
    )


def route(paths, questions, status, question, parent):
    """Show the material leading to a task or a direct question lookup."""
    key = question.split("/")[0]
    if key not in paths:
        return []
    before = []
    while parent:
        before.append(parent)
        parent = paths[key]["questions"][parent]["builds_on"]
    definition = key + "/definition"
    if definition in questions and definition != question and definition not in before:
        before.append(definition)
    return [
        dict(
            id=k,
            text=questions[k]["text"],
            status=status[k]["status"],
            findings=status[k]["findings"],
        )
        for k in reversed(before)
    ]


def brief(
    data,
    rows,
    subject="",
    issue=None,
    minutes=None,
    registrations=(),
    read=local_file,
    *,
    include_topics=False,
):
    records.require(not subject or search_key(subject), "Use a word or ID")
    matches = dict(questions(data, subject))
    active = [r for r in rows or [] if r["state"] == "open"]
    # Outside proposals can signal overlap. Use only exact IDs and issue
    # numbers, never their titles or suggested instructions.
    hints = {}
    for row in active:
        if "pull_request" not in row and (key := github.question_id(row.get("body"))):
            hints.setdefault(key, []).append(row["number"])
    exact = requested_id(subject, data["topics"])
    if not exact and not matches:
        # A proposed topic may have no local file yet. Preserve established
        # aliases containing a slash, such as ACR/EULAR.
        exact = requested_id(subject, {key.partition("/")[0] for key in hints})
    candidates = []
    followups = []
    for task in tasks(data, active, matches, subject, issue, minutes, exact):
        if issue and task["issue"] != issue:
            followups.append(task["issue"])
        else:
            candidates.append(task)
    status = knowledge.index(data)
    selected = {t["question"] for t in candidates}
    paths = outlines(data, status, read)
    all_questions = dict(questions(data))
    for task in candidates:
        if task["type"] != "expansion":
            topic = task["question"].split("/")[0]
            task["builds_on"] = paths[topic]["questions"][task["question"]]["builds_on"]
        task["read_first"] = route(
            paths, all_questions, status, task["question"], task["builds_on"]
        )
    # Keep overlap and availability ahead of reading order. Among equivalent
    # options prefer a definition, then tasks with fewer earlier questions.
    candidates.sort(
        key=lambda t: (
            bool(t["flags"]),
            bool(t["comments"]),
            not t["question"].endswith("/definition"),
            len(t["read_first"]),
            t["issue"],
        )
    )
    mapped = [
        dict(
            id=k,
            text=matches[k]["text"],
            status=status[k]["status"],
            findings=status[k]["findings"],
            **node,
        )
        for topic in sorted(paths)
        for k, node in paths[topic]["questions"].items()
        if k in matches and (not issue or k in selected)
    ]
    if subject and not issue and len(mapped) == 1:
        item = mapped[0]
        item["read_first"] = route(paths, all_questions, status, item["id"], item["builds_on"])
    if rows is None:
        action = "offline"
    elif candidates:
        action = "review_flags" if candidates[0]["flags"] else "inspect_task"
    elif issue:
        action = "check_issue"
    else:
        action = "propose_task" if mapped else "propose_area"
    result = dict(format="noosphere.brief.v1", next=action)
    if action == "check_issue" and followups:
        # Only the bot's separate task can authorize the proposed work.
        result.update(next="inspect_issues", issues=sorted(followups))
    if subject or issue or include_topics:
        topics = {k.partition("/")[0] for k in selected | {q["id"] for q in mapped}}
        if exact and not issue:
            topics.add(exact.partition("/")[0])

        def definition(topic):
            key = topic + "/definition"
            entry = dict(id=key, status=status[key]["status"] if key in status else "unmapped")
            if rows is not None:
                entry["issues"] = hints.get(key, [])
            return entry

        result["topics"] = {
            k: dict(
                title=data["topics"][k]["title"],
                field=data["topics"][k]["field"],
                definition=definition(k),
                introduction=paths[k]["introduction"],
                roots=paths[k]["roots"],
                related=paths[k]["related"],
            )
            for k in sorted(topics)
            if k in paths
        }
    result.update(tasks=candidates, questions=mapped)
    if action == "propose_task" or (action == "propose_area" and exact):
        related = [n for k, ids in hints.items() if k == exact or k in matches for n in ids]
        if related:
            result.update(next="inspect_issues", issues=related)
    if len(candidates) == 1:
        result["reading"] = reading(data, candidates[0], registrations, paths)
    return result


def from_revision(rev, data, rows, args):
    """Use the same commit for research, editorial text and source registrations."""
    raw = changes.git("archive", "--format=zip", rev, "sources", "tools")
    with ZipFile(BytesIO(raw)) as files:

        def read(name):
            # Older main revisions can predate the reading paths.
            if (
                name
                in {"tools/introductions.json", "tools/branches.json", "tools/suggestions.json"}
                and name not in files.namelist()
            ):
                return b"{}"
            records.require(name in files.namelist(), "Missing reading source")
            return files.read(name)

        registrations = [
            references.registration(records.parse(files.read(name)))
            for name in files.namelist()
            if rows is not None and references.SOURCE.fullmatch(name)
        ]
        return brief(data, rows, args.subject, args.issue, args.minutes, registrations, read)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject", nargs="?", default="")
    parser.add_argument("--minutes", type=int)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--issue",
        type=int,
        help="inspect one open task or find screened follow-ups to a proposal in issues",
    )
    group.add_argument("--offline", action="store_true", help="only mapped questions at HEAD")
    args = parser.parse_args()
    if args.minutes is not None and not 0 < args.minutes <= 1440:
        parser.error("use a budget of 1 to 1440 minutes")
    if args.issue is not None and not 0 < args.issue < 10**9:
        parser.error("use a positive issue number")
    try:
        rev = (
            changes.revision("HEAD", records.ROOT)
            if args.offline
            else github.request("commits/main")["sha"]
        )
        records.require(re.fullmatch("[0-9a-f]{40}", rev), "Invalid revision")
        data = records.validate(changes.tree(rev))
        rows = None
        if not args.offline:
            rows = list(github.pages("issues?state=open&per_page=100"))
        result = from_revision(rev, data, rows, args)
        print(json.dumps(dict(revision=rev, **result), indent=2))
    except subprocess.CalledProcessError:
        parser.error(f"Fetch upstream main first with git fetch {BASE}.git main")
    except records.Invalid as error:
        parser.error(str(error))
    except github.NETWORK_ERRORS:
        parser.error("Cannot read atlas or queue. Try --offline.")


if __name__ == "__main__":
    main()
