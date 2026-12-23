"""Read a Noosphere PR's current checks, repair guidance, approval and merge as JSON."""

import argparse
import json
import re

from review import feedback, notice
from review.publish import CONTEXTS
from tools import github
from tools.records import Invalid, require

ROOT = f"https://github.com/{github.REPO}"
RUN = re.compile(re.escape(ROOT) + r"/actions/runs/([1-9][0-9]*)")
SHA = re.compile(r"[0-9a-f]{40}")


def statuses(head):
    latest = {}
    for row in github.pages(f"commits/{head}/statuses?per_page=100"):
        name = row["context"]
        if name in CONTEXTS:
            latest.setdefault(name, row)
            if len(latest) == len(CONTEXTS):
                break
    return latest


def repairs(number, head, run, failed, after):
    """Return only local advice matching the exact bot note."""
    notes = []
    for row in github.pages(f"issues/{number}/comments?per_page=100"):
        body = (row.get("body") or "").replace("\r\n", "\n")
        if github.actions_bot(row.get("user")) and body.startswith(notice.MARK):
            notes.append((body, row["updated_at"]))
    if len(notes) != 1 or notes[0][1] < after:
        return []
    text = notes[0][0]
    try:
        obj = json.loads(text.split("```json\n", 1)[1].split("\n```", 1)[0])
        keys = ",".join(item["code"] for item in obj["problems"])
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        return []
    # A later publication job can fail after both required statuses succeed.
    publication = keys in {"APPROVAL", "MERGE"}
    if publication != (not failed):
        return []
    if text != notice.body(number, head, run, True, keys):
        return []
    return feedback.problems(keys)


def review(number, pr, latest):
    head = pr["head"]["sha"]
    empty = dict(
        review="unconfirmed",
        checks={},
        run_url=None,
        run_complete=False,
        conclusion=None,
        advisory_warning=False,
        problems=[],
        approved_by_ai=False,
    )
    if set(latest) != CONTEXTS:
        return empty
    url = next(iter(latest.values())).get("target_url") or ""
    link = RUN.fullmatch(url)
    if not link or not all(
        github.actions_bot(row.get("creator"))
        and row.get("target_url") == url
        and row["state"] in {"pending", "success", "failure", "error"}
        and row["created_at"] >= pr["created_at"]
        and (not pr["merged"] or row["created_at"] <= pr["merged_at"])
        for row in latest.values()
    ):
        return empty
    run = github.request("actions/runs/" + link[1])
    if not (
        run["id"] == int(link[1])
        and run["path"] == ".github/workflows/review.yml"
        and run["repository"]["full_name"] == github.REPO
        and all(row["created_at"] >= run["run_started_at"] for row in latest.values())
        and all(item["number"] == number for item in run["pull_requests"])
        and (
            (
                run["event"] == "pull_request_target"
                and run["head_sha"] == head
                and run["head_branch"] == pr["head"]["ref"]
            )
            or (
                run["event"] == "workflow_dispatch"
                and run["head_branch"] == "main"
                and github.actions_bot(pr.get("user"))
            )
        )
    ):
        return empty
    checks = {name: row["state"] for name, row in latest.items()}
    result = dict(
        empty,
        checks=checks,
        run_url=url,
        run_complete=run["status"] == "completed",
        conclusion=run.get("conclusion"),
        advisory_warning=(latest["Noosphere / AI review"].get("description") or "").startswith(
            ("Advisory review flagged", "AI advice unavailable")
        ),
    )
    if "pending" in checks.values():
        return dict(result, review="pending")
    failed = any(state != "success" for state in checks.values())
    after = max(row["created_at"] for row in latest.values())
    if not pr["merged"]:
        result["problems"] = repairs(number, head, run["id"], failed, after)
    if failed:
        return dict(result, review="held")
    reviews = github.pages(f"pulls/{number}/reviews?per_page=100")
    approved = any(
        github.ai_approval(row, head, url)
        and row.get("submitted_at", "") >= after
        and (not pr["merged"] or row["submitted_at"] <= pr["merged_at"])
        for row in github.latest_reviews(reviews)
    )
    return dict(
        result, review="held" if result["problems"] else "checks_passed", approved_by_ai=approved
    )


def compare_base(base):
    """Keep branch freshness separate from the recorded checks on a PR head."""
    try:
        main = github.request("commits/main")["sha"]
    except (KeyError, TypeError, *github.NETWORK_ERRORS):
        main = None
    if not isinstance(main, str) or not SHA.fullmatch(main):
        return dict(main_sha=None, base_matches_main=None)
    return dict(main_sha=main, base_matches_main=base == main)


def receipt(number, expected=None):
    require(0 < number < 10**9, "Use a positive PR number.")
    endpoint = f"pulls/{number}"
    pr = github.request(endpoint)
    head = pr["head"]["sha"]
    require(
        pr["number"] == number
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main"
        and SHA.fullmatch(pr["base"]["sha"])
        and SHA.fullmatch(head),
        "Expected a Noosphere PR targeting main.",
    )
    require(expected is None or expected == head, "The PR head differs from --head.")
    latest = statuses(head)
    result = review(number, pr, latest)
    # A new push, a new review of the same commit, or a merge can race the reads.
    current = github.request(endpoint)
    require(
        all(current[key] == pr[key] for key in ("state", "merged", "draft", "updated_at"))
        and all(
            current[side][key] == pr[side][key]
            for side in ("base", "head")
            for key in ("sha", "ref")
        )
        and statuses(head) == latest,
        "The PR or checks changed. Read the receipt again.",
    )
    if pr["state"] == "open" and not pr["merged"]:
        result.update(compare_base(pr["base"]["sha"]))
    return dict(
        format="noosphere.receipt.v1",
        pr=number,
        head_sha=head,
        base_sha=pr["base"]["sha"],
        state="merged" if pr["merged"] else pr["state"],
        draft=pr["draft"],
        merge_sha=pr["merge_commit_sha"] if pr["merged"] else None,
        **result,
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="On an open PR, base_matches_main compares the reported base with current main. "
        "If false, check the branch and update from main before resubmitting. "
        "A null value means the comparison was unavailable.",
    )
    parser.add_argument("pr", type=int)
    parser.add_argument("--head", help="require this full commit SHA")
    args = parser.parse_args()
    try:
        print(json.dumps(receipt(args.pr, args.head), indent=2))
    except Invalid as error:
        parser.error(str(error))
    except (KeyError, TypeError, *github.NETWORK_ERRORS):
        parser.error("Unable to verify this PR. Check its number, revision and GitHub access.")


if __name__ == "__main__":
    main()
