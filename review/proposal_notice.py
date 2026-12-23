"""Report a screen on the exact issue revision without publishing tasks."""

import os
import sys

from tools import github
from tools.changes import git

from . import feedback, leads, notice, queue
from .policy import check

MARK = "<!-- noosphere-screen-v1 -->\n"
INVALID = "Could not verify the current proposal and run."


def notify(number, run, sha, digest, result, reasons):
    check(0 < number < 10**9 and run > 0 and result in {"failure", "success"}, INVALID)
    existing = notice.find_note(number, MARK)
    if result == "success" and not existing:
        return
    if github.request("commits/main")["sha"] != sha:
        return
    _, packet = queue.read_proposal(number)
    if queue.fingerprint(number, packet, sha) != digest:
        return
    link = f"[Screening run]({notice.ROOT}/actions/runs/{run})"
    if result == "failure":
        details = (
            leads.MISSING
            if reasons == "LEADS"
            else "\n".join(
                f"- **{p['check']}** (`{p['code']}`) {p['action']}"
                for p in feedback.problems(reasons)
            )
        )
        text = f"### Proposal held\n\n{details}\n\nNo task was created. Edit this issue to retry."
    else:
        text = "### Proposal passed screening\n\nNo answer was approved."
    notice.deliver(number, existing, MARK + text + "\n\n" + link, "Proposal comment failed.")


if __name__ == "__main__":
    env = os.environ
    try:
        check(
            env["GITHUB_REPOSITORY"] == github.REPO
            and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_EVENT_NAME"] in {"issues", "workflow_dispatch"}
            and git("rev-parse", "HEAD").decode().strip() == env["GITHUB_SHA"],
            INVALID,
        )
        notify(
            int(env["NUMBER"]),
            int(env["GITHUB_RUN_ID"]),
            env["GITHUB_SHA"],
            env["REVIEW_DIGEST"],
            env["SCREEN"],
            env["REASONS"],
        )
    except Exception:
        sys.exit(INVALID)
