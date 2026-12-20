"""Public GitHub metadata for the issue queue, provenance and Pages snapshot."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import Request, urlopen

from .changes import git
from .records import SLUG, require

REPO = "cmeyer90/noosphere"
OWNER = REPO.split("/")[0]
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


def check_issue(finding):
    number = finding["issue"]
    issue = request(f"issues/{number}")
    require("pull_request" not in issue, f"#{number} is a PR, expected an issue")
    require(
        research_task(issue) and issue.get("state") == "open" and not issue.get("locked"),
        f"#{number} must be an open, unlocked triaged task",
    )
    require(
        question_id(issue.get("body")) == finding["question"],
        f"#{number} does not name this Question ID",
    )
    prior = finding_id(issue.get("body"))
    require(
        not prior or finding.get("responds_to") == prior,
        f"#{number} names {prior} as the finding to respond to",
    )
    labels = [x["name"] for x in issue.get("labels", [])]
    require(
        any(x in labels for x in ("atlas-ready", "in-progress", "correction")),
        f"#{number} must be a triaged research issue",
    )
    return f"Matched #{number} to {finding['question']}."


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
        actor.get("id") == 41898282
        and actor.get("login") == "github-actions[bot]"
        and actor.get("type") == "Bot"
        and "pull_request" not in item
        and match
        and "accepted" in labels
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
            actor.get("login") != "github-actions[bot]"
            or actor.get("type") != "Bot"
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
        reviewers = approved(pages(f"pulls/{number}/reviews?per_page=100"), pr)
        receipt = {"pr": number, "reviewers": reviewers}
        try:
            run = automated_review(
                pages(f"commits/{pr['head']['sha']}/statuses?per_page=100"), pr["merged_at"]
            )
            if run:
                receipt["automation"] = run
        except NETWORK_ERRORS:
            print("No automated review receipt available.", file=sys.stderr)
        receipts.append(receipt)
    return receipts


def provenance(live):
    # Each finding is append-only. Group them by the commit that first published them.
    history = git(
        "log",
        "--first-parent",
        "--diff-filter=A",
        "--no-renames",
        "--format=:%H",
        "--name-only",
        "--",
        "data/findings",
    ).decode()
    results, receipt_cache = {}, {}
    for line in history.splitlines():
        if line.startswith(":"):
            sha = line[1:]
        elif line.startswith("data/findings/") and line.endswith(".json"):
            key = line.rsplit("/", 1)[-1][:-5]
            if live and sha not in receipt_cache:
                try:
                    receipt_cache[sha] = review_receipts(sha)
                except NETWORK_ERRORS as e:
                    print(f"Review lookup unavailable for {sha[:8]} ({e})", file=sys.stderr)
                    receipt_cache[sha] = []
            results[key] = {"sha": sha, "reviews": receipt_cache.get(sha, [])}
    return results


def snapshot(live=False):
    commits = git("log", "--first-parent", "-24", "--format=%H%x00%cI%x00%s").decode()
    changes = [
        dict(zip(("sha", "date", "title"), line.split("\0", 2), strict=True))
        for line in commits.splitlines()
    ]
    info = dict(
        repo=REPO, commits=changes, tasks=[], activity=[], fetched=None, provenance=provenance(live)
    )
    if live:
        info["tasks"] = list(open_work())
        info["activity"] = [trim_issue(x) for x in request(ACTIVITY) if owned(x)]
        info["fetched"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return info
