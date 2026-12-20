"""Let the sole owner review a maintenance PR without authoring it as the owner."""

from __future__ import annotations

import os
import re
import sys

from tools import github
from tools.changes import git

from .collect import changed_entries, manifest
from .policy import Hold, check, file_rules, inspect_text
from .publish import request


def propose(env):
    check(
        env["GITHUB_REPOSITORY"] == github.REPO
        and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
        and env["GITHUB_ACTOR"] == env["TRIGGERED_BY"] == github.OWNER
        and env["GITHUB_REF"] == "refs/heads/main",
        "Only the owner can propose maintenance from main.",
    )
    branch = env["BRANCH"]
    check(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_/-]{0,125}", branch) and branch != "main",
        "Use a short branch name with letters, digits, underscores, hyphens and slashes.",
    )
    title, body = env["TITLE"], env["DESCRIPTION"]
    check(
        5 <= len(title) <= 220 and 10 <= len(body) <= 5000,
        "Give the change a short title and describe risks and tests.",
    )
    inspect_text(title)
    inspect_text(body, plain=False)
    base = env["GITHUB_SHA"]
    check(
        git("rev-parse", "HEAD").decode().strip() == base == github.request("commits/main")["sha"],
        "Select current main.",
    )
    head = github.request("git/ref/heads/" + branch)["object"]["sha"]
    check(re.fullmatch("[0-9a-f]{40}", head), "Invalid branch revision.")
    diff = github.request(f"compare/{base}...{head}?per_page=1")
    check(
        diff["status"] == "ahead" and diff["merge_base_commit"]["sha"] == base,
        "Update your branch from main first.",
    )
    files = changed_entries(manifest(base), manifest(head))
    file_rules(files, trusted=True)
    check(all(not p.startswith("data/") for p in files), "Use a normal PR for research data.")
    pr = request("POST", "pulls", {"base": "main", "head": branch, "title": title, "body": body})
    check(
        pr["head"]["sha"] == head
        and github.actions_bot(pr.get("user"))
        and type(pr["number"]) is int,
        "Check the branch and pull request before continuing.",
    )
    return pr["number"], head


def main():
    try:
        number, sha = propose(os.environ)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print(f"number={number}\nhead={sha}", file=out)
        print(
            f"[Review maintenance PR #{number}](https://github.com/{github.REPO}/pull/{number}). Owner approval is required."
        )
        return 0
    except Exception as error:
        print(
            str(error)
            if isinstance(error, Hold)
            else "Check the branch and confirm no PR already exists for it."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
