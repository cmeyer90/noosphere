"""Publish a revision-specific repair note using only trusted data and issue comments."""

import json
import os
import re
import sys
from urllib.error import HTTPError

from tools import github
from tools.changes import git

from .feedback import problems
from .policy import check
from .publish import CONTEXTS, request

MARK = "<!-- noosphere-review-v1 -->\n"
ROOT = "https://github.com/" + github.REPO
INVALID = "Could not confirm a current review for this pull request."
DELIVERY_ERROR = "PR comment delivery failed. Check the workflow's pull request permission."


def fell_behind(number, head, base, current, latest):
    """Confirm the former base is still the common ancestor and no newer run took over."""
    if not re.fullmatch("[0-9a-f]{40}", current):
        return False
    diff = github.request(f"compare/{current}...{head}?per_page=1")
    if not (
        diff.get("status") == "diverged"
        and diff.get("base_commit", {}).get("sha") == current
        and diff.get("merge_base_commit", {}).get("sha") == base
        and diff.get("behind_by", 0) > 0
    ):
        return False
    pr = github.request(f"pulls/{number}")
    fresh = {}
    for row in github.request(f"commits/{head}/statuses?per_page=100"):
        fresh.setdefault(row["context"], row)
    return (
        pr["state"] == "open"
        and not pr["locked"]
        and pr["head"]["sha"] == head
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main"
        and pr["base"]["sha"] == base
        and all(fresh.get(k) == latest[k] for k in CONTEXTS)
        and github.request("commits/main")["sha"] == current
    )


def body(number, head, run, held, reasons):
    url = f"{ROOT}/actions/runs/{run}"
    entries = problems(reasons) if held else []
    data = {
        "schema": "noosphere.review.v1",
        "pr": number,
        "head_sha": head,
        "run_url": url,
        "status": "held" if held else "checks_passed",
        "problems": entries,
    }
    heading = "Review held" if held else "Checks passed"
    parts = [
        MARK + f"### {heading} for `{head[:12]}`",
        f"[Review run]({url}) · [Review guide]({ROOT}/blob/main/docs/review.md)",
    ]
    if held:
        parts.append(
            "\n".join(f"- **{e['check']}** (`{e['code']}`) {e['action']}" for e in entries)
        )
        parts.append(
            "Check the evidence before revising. Automated checks can be wrong. Push fixes to this PR for a new review. Use only feedback matching the latest run and commit."
        )
    else:
        parts.append("The required checks now pass. Approval and merge are separate steps.")
    parts.append(
        "<details><summary>Agent feedback (JSON)</summary>\n\n```json\n"
        + json.dumps(data, indent=2)
        + "\n```\n</details>"
    )
    return "\n\n".join(parts)


def find_note(number, marker):
    return next(
        (
            c
            for c in github.pages(f"issues/{number}/comments?per_page=100")
            if github.actions_bot(c.get("user")) and (c.get("body") or "").startswith(marker)
        ),
        None,
    )


def notify(number, head, run, base, reasons, *, approval="", merge=""):
    check(0 < number < 10**9 and run > 0 and re.fullmatch("[0-9a-f]{40}", head), INVALID)
    existing = find_note(number, MARK)
    latest = {}
    for row in github.request(f"commits/{head}/statuses?per_page=100"):
        latest.setdefault(row["context"], row)
    for key in CONTEXTS:
        status = latest.get(key, {})
        if not (
            github.actions_bot(status.get("creator"))
            and status.get("target_url") == f"{ROOT}/actions/runs/{run}"
            and status.get("state") in {"success", "failure"}
        ):
            return
    held = any(latest[key]["state"] == "failure" for key in CONTEXTS)
    if not held and (approval == "failure" or merge == "failure"):
        held = True
        reasons = "APPROVAL" if approval == "failure" else "MERGE"
    if not held and not existing:
        return
    pr = github.request(f"pulls/{number}")
    # The merge job may already have closed an eligible research PR. Only resolve
    # an existing note for the verified bot merge of this exact revision.
    resolved = (
        not held
        and merge == "success"
        and pr["state"] == "closed"
        and pr.get("merged") is True
        and github.actions_bot(pr.get("merged_by"))
        and pr["base"]["sha"] == base
        and re.fullmatch("[0-9a-f]{40}", pr.get("merge_commit_sha") or "")
    )
    if not (
        (pr["state"] == "open" or resolved)
        and not pr["locked"]
        and pr["head"]["sha"] == head
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main"
    ):
        return
    current = github.request("commits/main")["sha"]
    if current != (pr["merge_commit_sha"] if resolved else base):
        # Only the refresh instruction can remain accurate across a base change.
        if not (
            pr["state"] == "open"
            and reasons == "BASE"
            and pr["base"]["sha"] == base
            and all(latest[k]["state"] == "failure" for k in CONTEXTS)
            and fell_behind(number, head, base, current, latest)
        ):
            return
    text = body(number, head, run, held, reasons)
    if held:
        # Leave an inspectable copy even if the comment is later edited or rejected.
        print(text, flush=True)
        if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary, "a", encoding="utf-8") as stream:
                print(text, file=stream)
    deliver(number, existing, text, DELIVERY_ERROR)


def deliver(number, existing, text, error):
    if existing:
        if existing["body"] == text:
            return
        check(type(existing["id"]) is int and existing["id"] > 0, INVALID)
        method, endpoint = "PATCH", f"issues/comments/{existing['id']}"
    else:
        method, endpoint = "POST", f"issues/{number}/comments"
    try:
        result = request(method, endpoint, {"body": text})
        check(github.actions_bot(result.get("user")), INVALID)
        check(result["body"].replace("\r\n", "\n") == text, INVALID)
        if existing:
            check(result.get("id") == existing["id"], INVALID)
    except Exception:
        sys.exit(error)


def main():
    env = os.environ
    check(
        env["GITHUB_REPOSITORY"] == github.REPO
        and env["GITHUB_REF"] == "refs/heads/main"
        and (
            env["GITHUB_EVENT_NAME"] == "pull_request_target"
            or (
                env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
                and env["GITHUB_ACTOR"] == github.OWNER
            )
        )
        and git("rev-parse", "HEAD").decode().strip() == env["GITHUB_SHA"],
        INVALID,
    )
    notify(
        int(env["NUMBER"]),
        env["HEAD_REV"],
        int(env["GITHUB_RUN_ID"]),
        env["GITHUB_SHA"],
        env["REASONS"] or ("OFFLINE" if env["AI"] == "failure" else "UNAVAILABLE"),
        approval=env["APPROVAL"],
        merge=env["MERGE"],
    )


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        sys.exit(f"Review metadata read failed (HTTP {error.code}).")
    except Exception:
        sys.exit(INVALID)
