"""Build a review packet without checking out, importing or running PR content."""

import base64
import json
import os
import re
import sys
from pathlib import Path

from tools import github, records, references
from tools.changes import git

from .policy import Hold, check, file_rules, fingerprint, no_hold, package


def manifest(sha):
    response = github.request("git/trees/" + sha + "?recursive=1")
    check(response.get("truncated") is False, "Incomplete Git tree. Request a smaller change.")
    result = {}
    for entry in response["tree"]:
        if entry["type"] == "tree":
            continue
        check(entry["path"] not in result, "Duplicate file path.")
        result[entry["path"]] = entry
    return result


def changed_entries(old, new):
    # A full diff also catches renames, hidden mode changes and deletions.
    result = {}
    for path in sorted(old.keys() | new.keys()):
        a, b = old.get(path), new.get(path)
        if a and b and all(a[k] == b[k] for k in ("sha", "type", "mode")):
            continue
        # Compare the modes from GitHub's two trees, never the local filesystem.
        result[path] = dict(b, base_mode=a["mode"] if a else None) if b else None
    return result


def collect(number, head, base):
    check(
        all(re.fullmatch(r"[0-9a-f]{40}", s) for s in [head, base]) and 0 < number < 10**9,
        "Invalid review revision.",
    )
    check(
        git("rev-parse", "HEAD").decode().strip() == base,
        "Trusted checkout does not match the review base.",
    )
    pr = github.request(f"pulls/{number}")
    check(
        pr["state"] == "open"
        and pr["base"]["repo"]["full_name"] == github.REPO
        and pr["base"]["ref"] == "main",
        "Expected an open PR targeting main.",
    )
    check(pr["head"]["sha"] == head, "The pull request has changed. Check the newest run.")
    check(
        github.request("commits/main")["sha"] == base, "The base has changed. Refresh your branch."
    )
    check(pr["changed_files"] <= 8, "Split this submission into smaller contributions.")
    diff = github.request(f"compare/{base}...{head}?per_page=1")
    check(
        diff["status"] == "ahead" and diff["merge_base_commit"]["sha"] == base,
        "Update the proposed branch from the latest main before review.",
    )
    trusted = (
        github.owned(pr)
        or github.actions_bot(pr.get("user"))
        or pr.get("author_association") == "COLLABORATOR"
    ) and (pr["head"].get("repo") or {}).get("full_name") == github.REPO
    entries = changed_entries(manifest(base), manifest(head))
    check(pr["changed_files"] == len(entries), "GitHub and Git disagree about the number of files.")
    packet = checked_packet(entries, trusted, pr["title"], pr["body"] or "")
    # Derive eligibility from verified blobs and the live task, never from PR metadata.
    kind = packet["submission"]["type"]
    packet["lane"] = "research" if research_only(kind, entries) else "owner"
    if packet["lane"] == "research":
        # A task created by Actions and a PR authored by Actions are distinct.
        if kind == "source" and trusted and github.actions_bot(pr.get("user")):
            reviewable(pr)
            packet["lane"] = "owner"
        elif (
            kind == "expansion"
            and packet["submission"].get("screened_topic")
            and trusted
            and github.actions_bot(pr.get("user"))
        ):
            reviewable(pr)
            packet["lane"] = "screened"
        else:
            ready(pr)
    return packet


def checked_packet(entries, trusted, title, description):
    """Use the same bounded, data-only inspection before opening and during review."""
    file_rules(entries, trusted)
    files = {}
    for path, item in entries.items():
        oid = item["sha"]
        check(re.fullmatch(r"[0-9a-f]{40}", oid), "Invalid object reference.")
        value = github.request("git/blobs/" + oid)
        check(value["sha"] == oid and value["encoding"] == "base64", "Unexpected Git object.")
        content = base64.b64decode(value["content"].replace("\n", ""), validate=True)
        check(len(content) == item["size"], "File size mismatch.")
        files[path] = content
    return package(
        records.load(),
        files,
        {"owner_branch": trusted, "title": title, "description": description},
        online=True,
    )


def research_only(kind, paths):
    if kind == "source":
        return len(paths) == 1 and all(references.SOURCE.fullmatch(p) for p in paths)
    if not paths or not all(records.RECORD.fullmatch(p) for p in paths):
        return False
    groups = {p.split("/")[1] for p in paths}
    if kind == "finding":
        return (
            len(paths) == 2
            and groups == {"findings", "guides"}
            and len({Path(p).stem for p in paths}) == 1
        )
    if kind == "guide":
        return len(paths) == 1 and groups == {"guides"}
    return kind == "expansion" and "topics" in groups and groups <= {"topics", "fields"}


def reviewable(pr):
    check(not pr.get("draft"), "Draft research is held until marked ready.")
    check(not pr.get("locked"), "Locked research cannot publish automatically.")
    no_hold(pr)


def ready(pr):
    """Automated approval and publication always require a different author."""
    reviewable(pr)
    check(not github.actions_bot(pr.get("user")), "The review bot may not approve its own PR.")


def completion_task(packet):
    """Refs leaves work open. Only an explicit line for the one validated task counts."""
    if packet["lane"] != "research" or packet["submission"]["type"] not in {"finding", "expansion"}:
        return ""
    links = re.findall(
        r"(?im)^(?:closes|fixes|resolves)[ \t]+#([1-9]\d*)[ \t\r]*$", packet["metadata"]["body"]
    )
    task = packet["task"]
    return task if links == [task.partition("-")[0]] else ""


def main():
    from .feedback import failure

    try:
        packet = collect(int(os.environ["NUMBER"]), os.environ["HEAD_REV"], os.environ["BASE_REV"])
        if os.environ.get("EXPECTED_PACKET"):
            check(
                fingerprint(packet) == os.environ["EXPECTED_PACKET"],
                "The reviewed proposal changed. Start a fresh run.",
            )
        Path(sys.argv[1]).write_text(json.dumps(packet, ensure_ascii=False), encoding="utf-8")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                print("lane=" + packet["lane"], file=out)
                print("fingerprint=" + fingerprint(packet), file=out)
                print("kind=" + packet["submission"]["type"], file=out)
                print("task=" + packet["task"], file=out)
                print("complete=" + completion_task(packet), file=out)
                print("metadata=" + fingerprint(packet["metadata"]), file=out)
        print("Verified the current head, file boundaries and change policy.")
        print(
            "Eligible for automated research review."
            if packet["lane"] == "research"
            else "Owner approval required. Automatic publication is disabled for this change."
        )
        return 0
    except Hold as e:
        failure(e, "INTEGRITY")
        print("Review held.", str(e))
    except records.Invalid as e:
        failure(e, "RECORD")
        print(
            "Record or issue validation failed. Run python3 atlas.py validate --base FETCH_HEAD --github locally for details."
        )
    except Exception as e:
        failure(e, "UNAVAILABLE")
        print("Could not verify the complete PR.", type(e).__name__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
