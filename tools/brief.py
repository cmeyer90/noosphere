"""Find tasks and sources in read-only JSON."""

import argparse
import json
import re
import subprocess
from io import BytesIO
from zipfile import ZipFile

from atlas import questions, search_key
from tools import changes, github, knowledge, records, references
from tools.reading import paths as reading_paths

BASE = f"https://github.com/{github.REPO}"
QUEUE = {"atlas-ready", "in-progress", "expansion"}
HOLDS = {"hold", "do not merge", "do-not-merge", "security"}
LINK = re.compile(r"(?im)^(?:closes|fixes|resolves|refs)[ \t]+#([1-9][0-9]{0,8})\b")


def section(body, title):
    match = re.search(rf"(?m)^### {title}\s+([^\n]+)", body)
    return match[1].strip() if match else ""


def tasks(data, rows, matches, term, issue, minutes):
    pulls = {}
    for row in rows:
        if "pull_request" in row:
            for number in set(LINK.findall(row.get("body") or "")):
                pulls.setdefault(int(number), []).append(row["number"])
    for item in rows:
        n = item["number"]
        if "pull_request" in item or (issue and n != issue):
            continue
        origin = github.screened(item)
        labels = {x["name"] for x in item["labels"]}
        if not (origin or github.owned(item)) or not labels & QUEUE:
            continue
        body = item.get("body") or ""
        key = github.question_id(body)
        if not key:
            continue
        topic = data["topics"].get(key.split("/")[0])
        expansion = "expansion" in labels
        parent = None
        if expansion:
            field = section(body, "Field ID")
            text = section(body, "Research question")
            path = section(body, "Approved path")
            parent = section(body, "Builds on") or None
            if parent and not any(q["id"] == parent for q in (topic or {}).get("questions", [])):
                continue
            if not (
                origin
                and field in data["fields"]
                and (not topic or topic["field"] == field)
                and not (topic and any(q["id"] == key for q in topic["questions"]))
                and path == f"data/topics/{key.split('/')[0]}.json"
            ):
                continue
            if not any(
                term in search_key(s) for s in [key, text, field, data["fields"][field]["title"]]
            ):
                continue
        elif key in matches:
            field, text = topic["field"], matches[key]["text"]
        else:
            continue
        prior = github.finding_id(body)
        estimate = re.fullmatch(
            r"([1-9][0-9]{0,3}) min(?:utes?)?", section(body, "Time budget"), re.I
        )
        duration = int(estimate[1]) if estimate else None
        flags = []
        if item["locked"] or item["assignees"] or "in-progress" in labels:
            flags.append("unavailable")
        if HOLDS.intersection(label.casefold() for label in labels):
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
            specialist="specialist review" in labels or field == "medicine",
            minutes=duration,
            pull_requests=sorted(pulls.get(n, [])),
            flags=flags,
        )


def reading(data, task, registrations):
    field, question = task["field"], task["question"]
    topic = question.split("/")[0]
    sources = {x["source"]["url"]: x["source"] for x in registrations if x["task"] == task["issue"]}
    related = {link["topic"] for link in data["topics"].get(topic, {}).get("links", [])}
    related.update(
        t["id"]
        for t in data["topics"].values()
        if any(link["topic"] == topic for link in t["links"])
    )
    for key, record in data["findings"].items():
        if record["question"].startswith(topic + "/"):
            for item in [record, data["guides"].get(key, {})]:
                for ref in item.get("sources", []):
                    sources.setdefault(ref["url"], ref)
    return dict(
        standard=data["fields"][field]["standard"],
        topic_path=f"data/topics/{topic}.json",
        related_topics=sorted(related),
        starting_sources=list(sources.values()),
    )


def brief(data, rows, subject="", issue=None, minutes=None, registrations=()):
    records.require(not subject or search_key(subject), "Use a word or ID")
    matches = dict(questions(data, subject))
    active = [r for r in rows or [] if r["state"] == "open"]
    candidates = list(tasks(data, active, matches, search_key(subject), issue, minutes))
    candidates.sort(key=lambda t: (bool(t["flags"]), bool(t["comments"]), t["issue"]))
    status = knowledge.index(data)
    selected = {t["question"] for t in candidates}
    paths = reading_paths(data["topics"])
    for task in candidates:
        if task["type"] != "expansion":
            topic = task["question"].split("/")[0]
            task["builds_on"] = paths[topic]["questions"][task["question"]]["builds_on"]
    mapped = [
        dict(
            id=k,
            text=v["text"],
            status=status[k]["status"],
            findings=status[k]["findings"],
            **paths[k.split("/")[0]]["questions"][k],
        )
        for k, v in matches.items()
        if not issue or k in selected
    ]
    mapped.sort(key=lambda q: (q["id"].split("/")[0], q["depth"]))
    if rows is None:
        action = "offline"
    elif candidates:
        action = "review_flags" if candidates[0]["flags"] else "inspect_task"
    elif issue:
        action = "check_issue"
    else:
        action = "propose_task" if mapped else "propose_area"
    result = dict(format="noosphere.brief.v1", next=action, tasks=candidates, questions=mapped)
    if action == "propose_task":
        related = [
            r["number"]
            for r in active
            if "pull_request" not in r and github.question_id(r.get("body")) in matches
        ]
        if related:
            result.update(next="inspect_issues", issues=related)
    if len(candidates) == 1:
        result["reading"] = reading(data, candidates[0], registrations)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject", nargs="?", default="")
    parser.add_argument("--minutes", type=int)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--issue", type=int)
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
        registrations = []
        if not args.offline:
            rows = list(github.pages("issues?state=open&per_page=100"))
            raw = changes.git("archive", "--format=zip", rev, "sources")
            with ZipFile(BytesIO(raw)) as sources:
                registrations = [
                    references.registration(records.parse(sources.read(name)))
                    for name in sources.namelist()
                    if references.SOURCE.fullmatch(name)
                ]
        result = brief(data, rows, args.subject, args.issue, args.minutes, registrations)
        print(json.dumps(dict(revision=rev, **result), indent=2))
    except subprocess.CalledProcessError:
        parser.error(f"Fetch upstream main first with git fetch {BASE}.git main")
    except records.Invalid as error:
        parser.error(str(error))
    except github.NETWORK_ERRORS:
        parser.error("Cannot read atlas or queue. Try --offline.")


if __name__ == "__main__":
    main()
