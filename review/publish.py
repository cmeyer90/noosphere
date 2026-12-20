"""Approve or merge the exact research revision screened by the trusted workflow.

These jobs run separately from the model. They use fixed GitHub endpoints and
only trusted main code. They never run a program, path or command from a PR.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass

from tools import github
from tools.changes import git
from tools.records import RECORD

from .collect import ready, research_only
from .policy import Hold, check, fingerprint, task_snapshot

CONTEXTS = {"Noosphere / integrity", "Noosphere / AI review"}
MOVED = "The PR, description or base changed. Review the current revision again."
BLOCKED = "Publication held. Check the required reviews, conversations, other checks and branch freshness."
ACTIONS_APP = 15368


@dataclass(frozen=True)
class Revision:
    number: int
    head: str
    base: str
    kind: str
    metadata: str
    run: int
    task: str

    def __post_init__(self):
        check(0 < self.number < 10**9 and self.run > 0, "Invalid PR or run.")
        check(all(re.fullmatch("[0-9a-f]{40}", v) for v in (self.head, self.base)), MOVED)
        check(
            self.head != self.base and self.kind in {"finding", "guide", "expansion"},
            "Outside research scope.",
        )
        check(re.fullmatch("[0-9a-f]{64}", self.metadata), MOVED)
        check(
            self.task == "none"
            if self.kind == "guide"
            else re.fullmatch("[1-9][0-9]{0,8}-[0-9a-f]{64}", self.task),
            MOVED,
        )

    @property
    def link(self):
        return f"https://github.com/{github.REPO}/actions/runs/{self.run}"

    @property
    def pull(self):
        return f"pulls/{self.number}"


def check_files(kind, files, count):
    """Repeat path checks independently of the read-only corpus validation."""
    paths = [f["filename"] for f in files]
    check(
        0 < count == len(paths) == len(set(paths)) <= 8 and research_only(kind, paths),
        "Unexpected research diff.",
    )
    for f in files:
        name = RECORD.fullmatch(f["filename"])
        may_modify = (kind == "guide" and name[1] == "guides") or (
            kind == "expansion" and name[1] == "topics"
        )
        check(
            not f.get("previous_filename")
            and (f["status"] == "added" or (may_modify and f["status"] == "modified")),
            "Unexpected file operation.",
        )


def verify_statuses(rev, statuses, checks):
    # The status API returns newest first. Never fall back to an older success.
    latest = {}
    for row in statuses:
        latest.setdefault(row["context"], row)
    check(CONTEXTS <= latest.keys(), BLOCKED)
    for context, row in latest.items():
        check(row.get("state") == "success", BLOCKED)
        if context in CONTEXTS:
            check(
                github.actions_bot(row.get("creator")) and row.get("target_url") == rev.link,
                "Both checks must come from this Actions review.",
            )
    runs = checks["check_runs"]
    check(len(runs) == checks["total_count"], BLOCKED)
    for job in runs:
        # This review's own jobs include the currently executing guard.
        if (job.get("app") or {}).get("id") == ACTIONS_APP and re.fullmatch(
            re.escape(rev.link) + r"/job/\d+", job.get("details_url") or ""
        ):
            continue
        check(
            job["status"] == "completed" and job["conclusion"] in {"success", "neutral", "skipped"},
            BLOCKED,
        )


def prior_reviews(rev, reviews):
    latest = github.latest_reviews(reviews)
    check(not any(r["state"] == "CHANGES_REQUESTED" for r in latest), BLOCKED)
    return any(github.ai_approval(r, rev.head, rev.link) for r in latest)


def guard(rev):
    files = github.request(rev.pull + "/files?per_page=100")
    checks = github.request(f"commits/{rev.head}/check-runs?filter=latest&per_page=100")
    verify_statuses(rev, github.pages(f"commits/{rev.head}/statuses?per_page=100"), checks)
    approved = prior_reviews(rev, github.pages(rev.pull + "/reviews?per_page=100"))
    if rev.task != "none":
        number = int(rev.task.split("-")[0])
        issue = github.request(f"issues/{number}")
        check(
            task_snapshot(number, issue) == rev.task, "The reviewed task changed. Run a new review."
        )
    check(github.request("commits/main")["sha"] == rev.base, MOVED)
    pr = github.request(rev.pull)
    check(
        pr["state"] == "open"
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main"
        and pr["base"]["sha"] == rev.base
        and pr["head"]["sha"] == rev.head,
        MOVED,
    )
    check(fingerprint({"title": pr["title"], "body": pr["body"] or ""}) == rev.metadata, MOVED)
    ready(pr)
    check_files(rev.kind, files, pr["changed_files"])
    check(pr.get("mergeable") is True, BLOCKED)
    return approved, pr.get("mergeable_state")


def request(method, endpoint, values):
    response = subprocess.run(
        ["gh", "api", "--method", method, f"repos/{github.REPO}/" + endpoint, "--input", "-"],
        input=json.dumps(values).encode(),
        capture_output=True,
        timeout=25,
    )
    check(
        response.returncode == 0,
        "GitHub rejected the request. Check protection rules and the latest revision.",
    )
    return json.loads(response.stdout)


def approve(rev):
    already, _ = guard(rev)
    if not already:
        answer = request(
            "POST",
            rev.pull + "/reviews",
            {
                "event": "APPROVE",
                "commit_id": rev.head,
                "body": github.approval_body(rev.link),
            },
        )
        check(
            github.ai_approval(answer, rev.head, rev.link),
            "Unable to confirm the exact bot approval.",
        )
    print("GitHub recorded the automated approval for the reviewed research commit.")


def merge(rev):
    # GitHub can take a few seconds to recalculate protection after approval.
    for delay in (0, 3, 6, 12):
        if delay:
            time.sleep(delay)
        approved, state = guard(rev)
        if approved and state in {"clean", "unstable"}:
            break
    else:
        raise Hold(BLOCKED)
    result = request(
        "PUT",
        rev.pull + "/merge",
        {
            "sha": rev.head,
            "merge_method": "squash",
            "commit_title": f"Publish research {rev.kind} (#{rev.number})",
            "commit_message": f"Approved by automated review of {rev.head}.\n{rev.link}",
        },
    )
    check(
        result.get("merged") is True and re.fullmatch("[0-9a-f]{40}", result.get("sha") or ""),
        BLOCKED,
    )
    print("GitHub merged the checked revision. Refreshing the public library.")


def complete(rev):
    """Finish only the reviewed task when this bot merged an explicit closure."""
    check(rev.kind in {"finding", "expansion"}, "No task to complete.")
    number = int(rev.task.split("-")[0])
    pr = github.request(rev.pull)
    check(
        pr.get("merged") is True
        and github.actions_bot(pr.get("merged_by"))
        and pr["head"]["sha"] == rev.head
        and pr["base"]["sha"] == rev.base
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main"
        and fingerprint({"title": pr["title"], "body": pr["body"] or ""}) == rev.metadata,
        MOVED,
    )
    ready(pr)
    links = re.findall(
        r"(?im)^(?:closes|fixes|resolves)[ \t]+#([1-9]\d*)[ \t\r]*$", pr["body"] or ""
    )
    if links != [str(number)]:
        print("No single completion instruction for this task. Leaving it unchanged.")
        return
    check(prior_reviews(rev, github.pages(rev.pull + "/reviews?per_page=100")), BLOCKED)
    endpoint = f"issues/{number}"
    issue = github.request(endpoint)
    if issue["state"] == "closed":
        print("The task is already closed.")
        return
    check(
        "pull_request" not in issue
        and github.owned(issue)
        and issue["state"] == "open"
        and not issue.get("locked")
        and task_snapshot(number, issue) == rev.task,
        "Task changed. Check it separately.",
    )
    result = request("PATCH", endpoint, {"state": "closed", "state_reason": "completed"})
    check(
        result["state"] == "closed" and result["number"] == number, "Could not confirm completion."
    )
    print(f"Completed research task #{number}.")


def main():
    try:
        env = os.environ
        check(
            env["GITHUB_EVENT_NAME"] == "pull_request_target"
            and env["GITHUB_REPOSITORY"] == github.REPO
            and env["GITHUB_REF"] == "refs/heads/main"
            and env["LANE"] == "research",
            "Unexpected review context.",
        )
        rev = Revision(
            int(env["NUMBER"]),
            env["HEAD_REV"],
            env["GITHUB_SHA"],
            env["KIND"],
            env["METADATA"],
            int(env["GITHUB_RUN_ID"]),
            env["TASK"],
        )
        check(git("rev-parse", "HEAD").decode().strip() == rev.base, MOVED)
        {"approve": approve, "merge": merge, "complete": complete}[sys.argv[1]](rev)
        return 0
    except Exception as err:
        print(
            str(err)
            if isinstance(err, Hold)
            else "Publication stopped. GitHub state could not be verified."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
