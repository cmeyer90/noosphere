"""Public GitHub metadata for the issue queue, provenance and Pages snapshot."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import Request, urlopen

from .changes import diff, git
from .records import SLUG, require

REPO = "cmeyer90/noosphere"
OWNER = REPO.split("/")[0]
HOLDS = {"hold", "do not merge", "do-not-merge", "security"}
TASKS = "issues?state=open&labels=atlas-ready&per_page=100"
ACTIVITY = "issues?state=all&sort=updated&direction=desc&per_page=40"
NETWORK_ERRORS = (URLError, TimeoutError, ConnectionError, ValueError, OSError)


def request(endpoint):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Noosphere-Atlas"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request("https://api.github.com/repos/" + REPO + "/" + endpoint, headers=headers)
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def pages(endpoint):
    page = 1
    while True:
        rows = request(endpoint + f"&page={page}")
        yield from rows
        if len(rows) < 100:
            break
        page += 1


def question_id(body):
    match = re.search(
        rf"^### Question ID\s+\x60?({SLUG}/{SLUG})\x60?[ \t\r]*$", body or "", re.MULTILINE
    )
    return match[1] if match else None


def finding_id(body):
    match = re.search(rf"^### Finding ID\s+\x60?({SLUG})\x60?[ \t\r]*$", body or "", re.MULTILINE)
    return match[1] if match else None


def triaged_issue(number):
    """Check the live research task before validating a finding or a new source."""
    issue = request(f"issues/{number}")
    require("pull_request" not in issue, f"#{number} is a PR, expected an issue")
    labels = {x["name"] for x in issue.get("labels", [])}
    require(not HOLDS & {x.casefold() for x in labels}, f"Task #{number} is on hold")
    require(
        research_task(issue) and issue.get("state") == "open" and not issue.get("locked"),
        f"#{number} must be an open, unlocked triaged task",
    )
    require(
        labels & {"atlas-ready", "in-progress", "correction"},
        f"#{number} must be a triaged research issue",
    )
    return issue


def checked_issue(finding):
    number = finding["issue"]
    issue = triaged_issue(number)
    require(
        question_id(issue.get("body")) == finding["question"],
        f"#{number} does not name this Question ID",
    )
    prior = finding_id(issue.get("body"))
    require(
        not prior or finding.get("responds_to") == prior,
        f"#{number} names {prior} as the finding to respond to",
    )
    return issue


def check_issue(finding):
    checked_issue(finding)
    return f"Matched #{finding['issue']} to {finding['question']}."


def approval_body(link):
    return (
        "Noosphere AI approved the research on this exact revision.\n\n"
        f"[Integrity and AI review]({link}) passed. Automated screening can miss errors. "
        "No human or specialist endorsement is implied."
    )


def actions_bot(user):
    return bool(
        user
        and user.get("id") == 41898282
        and user.get("login") == "github-actions[bot]"
        and user.get("type") == "Bot"
    )


def ai_approval(review, head, link):
    """Require the native approval and the same run as both status checks."""
    return bool(
        link
        and actions_bot(review.get("user"))
        and review["state"] == "APPROVED"
        and review["commit_id"] == head
        and (review.get("body") or "").replace("\r\n", "\n").strip() == approval_body(link)
    )


def latest_reviews(reviews):
    latest = {}
    for review in reviews:
        user_id = (review.get("user") or {}).get("id")
        if user_id and review["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            latest[user_id] = review
    return list(latest.values())


def owned(item):
    # Applying a label does not freeze text. The author can keep editing it.
    return (item.get("user") or {}).get("login") == OWNER


def screened(item):
    """Admit only the bot's separate task. Never syndicate editable outside proposals."""
    actor = item.get("user") or {}
    labels = {label["name"] for label in item.get("labels", [])}
    body = (item.get("body") or "").replace("\r\n", "\n")
    match = re.match(
        r"^<!-- noosphere-proposal-v1 ([1-9]\d{0,8}) [a-f0-9]{64} -->\n\n"
        r"Screened from #\1 by \[automated review\]\(https://github\.com/"
        + re.escape(REPO)
        + r"/actions/runs/[1-9]\d*\)\.\n",
        body,
    )
    if (
        actions_bot(actor)
        and "pull_request" not in item
        and match
        and "accepted" in labels
        and not {v.casefold() for v in labels} & HOLDS
        and question_id(body)
        and re.search(rf"\n### Field ID\n\n{SLUG}\n", body)
        and re.search(r"\n### Research question\n\n[^\n]{9,279}\?\n", body)
        and (("expansion" in labels) == ("### Approved path\n" in body))
        and not {"expansion", "atlas-ready"} <= labels
        and ("### Field ID\n\nmedicine\n" not in body or "specialist review" in labels)
    ):
        return int(match[1])
    return None


def research_task(item):
    return owned(item) or (
        screened(item) and not any(x["name"] == "expansion" for x in item["labels"])
    )


def trim_issue(item):
    keys = (
        "number",
        "title",
        "state",
        "created_at",
        "updated_at",
        "closed_at",
        "comments",
        "locked",
    )
    small = {k: item.get(k) for k in keys}
    if origin := screened(item):
        small["proposal"] = origin
    small["assignees"] = [a["login"] for a in item.get("assignees", [])]
    small["labels"] = [{"name": x["name"]} for x in item.get("labels", [])]
    small["body"] = (item.get("body") or "")[:5000]
    if "pull_request" in item:
        small["pull_request"] = {"merged_at": item["pull_request"].get("merged_at")}
    return small


def open_work():
    """Include triaged work and open PRs in the static queue snapshot."""
    for item in pages("issues?state=open&per_page=100"):
        if not (owned(item) or screened(item)):
            if "pull_request" in item and item.get("state") == "open":
                links = re.findall(
                    r"(?im)^(?:closes|fixes|resolves|refs)[ \t]+#([1-9][0-9]{0,8})\b",
                    item.get("body") or "",
                )
                if links:
                    hint = {k: item[k] for k in ("number", "updated_at", "state")}
                    yield dict(hint, pull_request={}, mentions=sorted(set(map(int, links))))
            continue
        labels = {label["name"] for label in item["labels"]}
        if (
            "pull_request" in item
            or screened(item)
            or labels.intersection({"in-progress", "atlas-ready"})
        ):
            yield trim_issue(item)


def tasks():
    return [trim_issue(x) for x in pages(TASKS) if research_task(x) and "pull_request" not in x]


def approved(review_rows, pr):
    """Conservative signal of a GitHub approval, never a rating of scientific validity."""
    latest = {}
    for review in review_rows:
        user = review.get("user") or {}
        login = user.get("login")
        if not login or login == pr["user"]["login"] or user.get("type") != "User":
            continue
        if review["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            latest[login] = review
    return sorted(
        login
        for login, row in latest.items()
        if row["state"] == "APPROVED"
        and row["commit_id"] == pr["head"]["sha"]
        and row.get("submitted_at")
        and row["submitted_at"] <= pr["merged_at"]
    )


def automated_review(rows, merged_at):
    """Require two successes from the same Actions run, before publication."""
    pending = {"Noosphere / integrity", "Noosphere / AI review"}
    links = set()
    for row in rows:
        name = row.get("context")
        if name not in pending or row.get("created_at", "") > merged_at:
            continue
        actor = row.get("creator") or {}
        target = row.get("target_url") or ""
        if (
            not actions_bot(actor)
            or not row.get("created_at")
            or row["state"] != "success"
            or not re.fullmatch(r"https://github\.com/" + REPO + r"/actions/runs/[1-9]\d*", target)
        ):
            return None
        links.add(target)
        pending.remove(name)
        if not pending:
            return next(iter(links)) if len(links) == 1 else None
    return None


def review_receipts(sha):
    receipts = []
    for pr in request(f"commits/{sha}/pulls"):
        if (
            not pr["merged_at"]
            or pr["base"]["ref"] != "main"
            or pr["base"]["repo"]["full_name"] != REPO
            or pr["merge_commit_sha"] != sha
        ):
            continue
        number = pr["number"]
        reviews = list(pages(f"pulls/{number}/reviews?per_page=100"))
        reviewers = approved(reviews, pr)
        receipt = {"pr": number, "reviewers": reviewers}
        try:
            run = automated_review(
                pages(f"commits/{pr['head']['sha']}/statuses?per_page=100"), pr["merged_at"]
            )
            if run:
                receipt["automation"] = run
                if any(
                    ai_approval(review, pr["head"]["sha"], run)
                    and review.get("submitted_at")
                    and review["submitted_at"] <= pr["merged_at"]
                    for review in latest_reviews(reviews)
                ):
                    receipt["approved_by_ai"] = True
        except NETWORK_ERRORS:
            receipt["automation_lookup"] = "unavailable"
            print("No automated review receipt available.", file=sys.stderr)
        receipts.append(receipt)
    return receipts


def provenance(live):
    # Findings are append-only. Guides can change independently, so never
    # credit a later guide review to the historical finding, or vice versa.
    # Git shows the oldest visible commit of a shallow clone as introducing
    # every file it contains. Its reviews may concern entirely different files.
    boundary = set()
    if git("rev-parse", "--is-shallow-repository").strip() == b"true":
        boundary.update(
            git("rev-list", "--first-parent", "--max-parents=0", "HEAD").decode().split()
        )
    history = git(
        "log",
        "--first-parent",
        "--no-renames",
        "--format=:%H",
        "--name-only",
        "--",
        "data/findings",
        "data/guides",
    ).decode()
    findings, guides, receipt_cache = {}, {}, {}
    for line in history.splitlines():
        if line.startswith(":"):
            sha = line[1:]
        elif line.startswith("data/") and line.endswith(".json"):
            key = line.rsplit("/", 1)[-1][:-5]
            if line.startswith("data/findings/"):
                findings.setdefault(key, sha)
            elif line.startswith("data/guides/"):
                guides.setdefault(key, sha)

    def at(commit):
        if commit in boundary:
            return {"sha": commit, "reviews": [], "review_lookup": "shallow"}
        if not live:
            return {"sha": commit, "reviews": [], "review_lookup": "offline"}
        if commit not in receipt_cache:
            try:
                receipt_cache[commit] = review_receipts(commit)
            except NETWORK_ERRORS as e:
                print(f"Review lookup unavailable for {commit[:8]} ({e})", file=sys.stderr)
                receipt_cache[commit] = None
        if receipt_cache[commit] is None:
            return {"sha": commit, "reviews": [], "review_lookup": "unavailable"}
        reviews = receipt_cache[commit]
        result = {"sha": commit, "reviews": reviews}
        if any(row.get("automation_lookup") for row in reviews):
            result["review_lookup"] = "partial"
        return result

    results = {}
    for key, sha in findings.items():
        results[key] = at(sha)
        if key in guides and guides[key] != sha:
            results[key]["guide"] = at(guides[key])
    return results


def mark_local(info, paths):
    """Never present an old commit's approval as covering an unpublished edit."""
    for path in paths:
        if path not in {"atlas.py", "review/access.json"} and not path.startswith(
            ("data/", "sources/", "tools/")
        ):
            continue
        info["local_changes"] = True
        match = re.fullmatch(rf"data/(findings|guides)/({SLUG})\.json", path)
        if not match:
            continue
        kind, key = match.groups()
        history = info["provenance"].setdefault(key, {"reviews": []})
        if kind == "guides":
            history["guide"] = {"local": True, "reviews": []}
        else:
            # An unchanged guide can share the original finding's commit.
            if "guide" not in history and history.get("sha"):
                history["guide"] = dict(history)
            history.pop("sha", None)
            history.pop("review_lookup", None)
            history.update(local=True, reviews=[])


def snapshot(live=False):
    commits = git("log", "--first-parent", "-24", "--format=%H%x00%cI%x00%s").decode()
    changes = [
        dict(zip(("sha", "date", "title"), line.split("\0", 2), strict=True))
        for line in commits.splitlines()
    ]
    info = dict(
        repo=REPO, commits=changes, tasks=[], activity=[], fetched=None, provenance=provenance(live)
    )
    mark_local(info, diff("HEAD"))
    if live:
        info["tasks"] = list(open_work())
        info["activity"] = [trim_issue(x) for x in request(ACTIVITY) if owned(x)]
        info["fetched"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return info
