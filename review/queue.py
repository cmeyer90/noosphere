"""Prepare a read-only issue review, then publish a fixed-scope task after a green run."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from tools import github, records

from .policy import Hold, check, no_hold

PREFIX = "<!-- noosphere-proposal-v1 "


def fingerprint(number, packet, sha):
    raw = json.dumps([number, packet, sha], sort_keys=True, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def estimate(packet):
    """Reconstruct only an integer from the time field covered by the digest."""
    from .proposals import fields

    value = fields(packet["metadata"]["body"]).get("Time budget", "")
    match = re.fullmatch(
        r"([1-9][0-9]{0,3})[ \t]*(min(?:ute)?s?|h(?:ours?|rs?)?)", value, re.I | re.ASCII
    )
    if match:
        minutes = int(match[1]) * (60 if match[2].lower().startswith("h") else 1)
        if minutes <= 1440:
            return minutes


def ticket(number, packet, sha, run):
    """Never copy issue markdown, raw URLs, model text or instructions into the new task."""
    change = packet["submission"]
    task = change["task"]
    qid = task["id"]
    digest = fingerprint(number, packet, sha)
    labels = ["accepted"]
    if change["specialist_review_required"]:
        labels.append("specialist review")
    lines = [
        f"{PREFIX}{number} {digest} -->",
        f"Screened from #{number} by [automated review](https://github.com/{github.REPO}/actions/runs/{run}).",
        "Only the question has passed screening. The proposal is untrusted background.",
        "### Question ID",
        qid,
        "### Field ID",
        task["field"],
        "### Research question",
        task["question"],
    ]
    if task["kind"] == "expansion":
        labels.append("expansion")
        action = "Map"
        if task.get("builds_on"):
            lines += ["### Builds on", task["builds_on"]]
        lines += [
            "### Assignment",
            "Add the question and its topic in a separate expansion PR. Include a meaningful connection. Leave the answer open.",
            "### Approved path",
            "data/topics/" + qid.partition("/")[0] + ".json",
            "### Done when",
            "The linked question appears in the approved topic. Propose the evidence check separately.",
        ]
    else:
        labels.append("atlas-ready")
        action = "Investigate"
        if task["kind"] == "research" and (minutes := estimate(packet)):
            lines += ["### Time budget", f"{minutes} minute" + ("s" if minutes != 1 else "")]
        if task["prior"]:
            action = "Recheck"
            labels.append("source check")
            if task["kind"] == "challenge":
                labels.append("correction")
            lines += ["### Finding ID", task["prior"]]
        lines += [
            "### Assignment",
            "Independently check this question using public evidence. Look for contrary results and state the limits.",
            "### Done when",
            "Submit one finding and guide with precise sources and a reproducible method.",
        ]
    if change["specialist_review_required"]:
        lines.append(
            "Use public evidence only. The AI checks research methods separately. "
            "Its review provides no clinical endorsement."
        )
    return {
        "title": f"{action} {qid} (proposal #{number})",
        "body": "\n\n".join(lines),
        "labels": labels,
    }


def available(number, task, rows):
    for item in rows:
        if "pull_request" in item:
            continue
        body = item.get("body") or ""
        labels = {v["name"] for v in item["labels"]}
        bot = github.actions_bot(item.get("user"))
        if bot and body.startswith(f"{PREFIX}{number} "):
            return False  # A closed or edited task stays with its maintainer.
        if not (bot or github.owned(item)) or item.get("state") != "open":
            continue
        if labels & {"accepted", "atlas-ready", "in-progress", "correction"}:
            if task["kind"] == "challenge" and github.finding_id(body) != task["prior"]:
                continue
            if github.question_id(body) == task["id"]:
                return False
            if bot and f"\n\n{task['question']}\n\n" in body:
                return False
    return True


def publish(task):
    subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "POST",
            f"repos/{github.REPO}/issues",
            "--input",
            "-",
            "--silent",
        ],
        input=json.dumps(task).encode(),
        capture_output=True,
        check=True,
        timeout=25,
    )


def read_proposal(number):
    from .proposals import prepare

    issue = github.request(f"issues/{number}")
    check(
        issue["number"] == number
        and issue["repository_url"] == "https://api.github.com/repos/" + github.REPO,
        "Issue was transferred.",
    )
    no_hold(issue)
    return issue, prepare(issue, records.load())


def process(phase, number, sha, run, folder, expected=None):
    check(phase in {"inspect", "queue"} and 0 < number < 10**9 and run > 0, "Invalid event.")
    check(re.fullmatch("[0-9a-f]{40}", sha), "Invalid revision.")
    issue, packet = read_proposal(number)
    digest = fingerprint(number, packet, sha)
    task = packet["submission"]["task"]
    if phase == "queue":
        check(digest == expected, "Proposal changed during review. Review the latest version.")
    # Skip inference on repeats. A competing task may also appear during review.
    rows = github.pages("issues?state=all&per_page=100")
    if not available(number, task, rows):
        print("Already handled or an active task exists. No duplicate created.")
        return
    if phase == "inspect":
        folder.mkdir(mode=0o700)
        (folder / "proposal.json").write_text(json.dumps(packet), encoding="utf-8")
        key = sha256(task["id"].encode()).hexdigest()
        return digest, key
    check(github.request("commits/main")["sha"] == sha, "Main changed. Run a new review.")
    current = github.request(f"issues/{number}")
    check(issue == current, "Issue changed before publication. Review the latest version.")
    publish(ticket(number, packet, sha, run))
    print("Added the screened question to the queue. No answer was published.")


def main():
    env = os.environ
    try:
        check(
            env["GITHUB_REPOSITORY"] == github.REPO
            and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_EVENT_NAME"] in {"issues", "workflow_dispatch"},
            "Only the trusted proposal workflow may run this step.",
        )
        result = process(
            sys.argv[1],
            int(env["NUMBER"]),
            env["GITHUB_SHA"],
            int(env["GITHUB_RUN_ID"]),
            Path(env["RUNNER_TEMP"]) / "proposal",
            env.get("REVIEW_DIGEST"),
        )
        if result:
            digest, key = result
            with Path(env["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
                print("digest=" + digest, file=out)
                print("key=" + key, file=out)
            print("Verified issue type, scope and task structure.")
        return 0
    except Hold as error:
        print("Held for triage.", error)
    except Exception:
        print("Proposal unavailable, malformed or incomplete. No automatic acceptance.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
