"""Inspect proposed research as data, using the validator from the base commit."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .records import COLLECTIONS, MAX_BYTES, RECORD, ROOT, Invalid, parse, require, validate


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


def revision(ref, root):
    return (
        git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}", cwd=root)
        .decode()
        .strip()
    )


def diff(base, head=None, root=ROOT):
    """Return changed paths, including local untracked files for the author."""
    base = revision(base, root)
    refs = [base, revision(head, root)] if head else [base]
    fields = git("diff", "--no-renames", "--name-status", "-z", *refs, "--", cwd=root).split(b"\0")[
        :-1
    ]
    changes = {
        p.decode(): status.decode() for status, p in zip(fields[::2], fields[1::2], strict=True)
    }
    if not head:
        names = git("ls-files", "--others", "--exclude-standard", "-z", cwd=root)
        changes.update({p.decode(): "A" for p in names.split(b"\0") if p})
    return changes


def tree(ref, root=ROOT):
    """Read regular JSON blobs only. Never import or execute the submitted tree."""
    sha = revision(ref, root)
    groups = {name: {} for name in COLLECTIONS}
    manifest = git("ls-tree", "-r", "-z", "-l", sha, "--", "data", cwd=root)
    for entry in manifest.split(b"\0"):
        if not entry:
            continue
        meta, raw_path = entry.split(b"\t", 1)
        path = raw_path.decode()
        mode, kind, oid, size = meta.split()
        match = RECORD.fullmatch(path)
        require(
            match and mode == b"100644" and kind == b"blob", f"unexpected path or mode {path!r}"
        )
        require(int(size) <= MAX_BYTES, f"record too large {path}")
        try:
            groups[match[1]][match[2]] = parse(git("cat-file", "blob", oid.decode(), cwd=root))
        except Invalid as e:
            raise Invalid(f"{path}: {e}") from e
    return groups


def policy(changes, base, result):
    """A finding, an atlas expansion or a separate maintenance change."""
    records = [p for p in changes if p == "data" or p.startswith("data/")]
    if not records:
        return "Maintenance change. Review code and workflow changes separately."
    require(
        len(records) == len(changes), "separate data and maintenance changes into different PRs"
    )
    for path in records:
        require(RECORD.fullmatch(path), f"unexpected record path {path!r}")
    findings = [p for p in records if p.startswith("data/findings/")]
    if findings:
        require(
            len(records) == 1 and changes[findings[0]] == "A",
            "submit a single new finding, never modify or delete an existing one",
        )
        finding = result["findings"][Path(findings[0]).stem]
        require("issue" in finding, "a new finding must cite its GitHub issue number")
        return (
            f"One finding for issue #{finding['issue']}. Evidence still needs independent review."
        )
    for path in records:
        if changes[path] == "A":
            continue
        name = Path(path).stem
        require(
            path.startswith("data/topics/") and changes[path] == "M",
            "area changes may add records or append to a topic, never remove or replace records",
        )
        old, new = base["topics"][name], result["topics"][name]
        for key, value in old.items():
            if key in {"aliases", "questions", "links"}:
                require(new[key][: len(value)] == value, f"{name}.{key} is append-only")
            else:
                require(new[key] == value, f"cannot rewrite {name}.{key}")
        require(new != old, f"{name} has no new material")
    return "Atlas expansion. Check the linked proposal and field standards before merging."


def check_change(base, head=None, local=None, root=ROOT, online=False):
    changes = diff(base, head, root)
    before = tree(base, root)
    if head:
        after = validate(tree(head, root))
    else:
        after = validate(local)
    report = policy(changes, before, after)
    if online:
        from .github import check_issue

        for new_id in after["findings"].keys() - before["findings"].keys():
            report += " " + check_issue(after["findings"][new_id])
    return report
