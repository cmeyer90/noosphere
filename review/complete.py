"""Close the unchanged task selected by the read-only audit after a successful merge."""

import os
import re
import sys

from tools import github
from tools.changes import git

from .policy import Hold, check, task_snapshot
from .publish import request


def complete(task, kind):
    check(kind in {"finding", "expansion"}, "Unexpected contribution type.")
    check(re.fullmatch(r"[1-9]\d{0,8}-[0-9a-f]{64}", task), "Invalid task reference.")
    number = int(task.partition("-")[0])
    endpoint = f"issues/{number}"
    issue = github.request(endpoint)
    if issue["state"] == "closed":
        print("The task is already closed.")
        return
    labels = {x["name"] for x in issue["labels"]}
    if kind == "expansion":
        eligible = (github.owned(issue) or github.screened(issue)) and {
            "accepted",
            "expansion",
        } <= labels
    else:
        eligible = github.research_task(issue) and "expansion" not in labels
    check(
        "pull_request" not in issue
        and eligible
        and issue["state"] == "open"
        and not issue.get("locked")
        and task_snapshot(number, issue) == task,
        "The task has changed. Check it separately.",
    )
    result = request("PATCH", endpoint, {"state": "closed", "state_reason": "completed"})
    check(
        result["state"] == "closed" and result["number"] == number, "Could not confirm completion."
    )
    print(f"Completed research task #{number}.")


if __name__ == "__main__":
    try:
        check(
            os.environ["GITHUB_REPOSITORY"] == github.REPO
            and os.environ["GITHUB_EVENT_NAME"] == "pull_request_target"
            and os.environ["GITHUB_REF"] == "refs/heads/main"
            and git("rev-parse", "HEAD").decode().strip() == os.environ["GITHUB_SHA"],
            "Unexpected task context.",
        )
        complete(os.environ["TASK"], os.environ["KIND"])
    except Exception as error:
        print(str(error) if isinstance(error, Hold) else "Unable to verify task completion.")
        sys.exit(1)
