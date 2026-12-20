"""Build a review packet without checking out, importing or running PR content."""

import base64
import json
import os
import re
import sys
from pathlib import Path

from tools import github, records
from tools.changes import git

from .policy import Hold, check, file_rules, package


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
        result[path] = b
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
    trusted = (github.owned(pr) or pr.get("author_association") == "COLLABORATOR") and (
        pr["head"].get("repo") or {}
    ).get("full_name") == github.REPO
    entries = changed_entries(manifest(base), manifest(head))
    file_rules(entries, trusted)
    check(pr["changed_files"] == len(entries), "GitHub and Git disagree about the number of files.")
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
        {"owner_branch": trusted, "title": pr["title"], "description": pr["body"] or ""},
        online=True,
    )


def main():
    try:
        packet = collect(int(os.environ["NUMBER"]), os.environ["HEAD_REV"], os.environ["BASE_REV"])
        Path(sys.argv[1]).write_text(json.dumps(packet, ensure_ascii=False), encoding="utf-8")
        print("Verified the current head, file boundaries and change policy.")
        return 0
    except Hold as e:
        print("Review held.", str(e))
    except records.Invalid:
        print(
            "Record or issue validation failed. Run python3 atlas.py validate --base FETCH_HEAD --github locally for details."
        )
    except Exception as e:
        print("Could not verify the complete PR.", type(e).__name__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
