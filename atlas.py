#!/usr/bin/env python3
"""Agent and maintainer entry point. Requires Python 3.10+ and Git."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from tools import changes, github, knowledge, reading, references
from tools.brief import brief, section
from tools.discovery import questions, requested_id, search_key
from tools.records import ROOT, load, require, slug, summary

SITE = ROOT / "_site"


def printable(text):
    """Keep control characters in GitHub titles and descriptions out of terminals."""
    return "".join(c for c in text if c.isprintable())[:500]


def work(content, phrase, offline):
    rows = None if offline else list(github.pages("issues?state=open&per_page=100"))
    result = brief(content, rows, phrase, include_topics=True)
    shown = set()

    def introduce(qid):
        key = qid.split("/")[0]
        if key in shown or key not in result["topics"]:
            return
        shown.add(key)
        subject = result["topics"][key]
        intro = subject["introduction"]
        label = {
            "guide": "editorial introduction",
            "lead": "reading lead",
            "scope": "research scope",
            "answer": "current definition",
        }[intro["kind"]]
        print(f"\n{printable(subject['title'])} [{label}]")
        print(printable(intro["text"]))
        if source := intro.get("source"):
            print(f"  {printable(source['author'])}  {printable(source['url'])}")
        elif finding := intro.get("finding"):
            print(f"  See data/findings/{finding}.json")
        if subject["field"] == "medicine":
            print("  For research only. A personal medical assessment requires a clinician.")

    if rows is not None:
        # Only display issue text for trusted tasks selected by the brief.
        # A PR reference warrants a check, but cannot reserve another task.
        issues = {row["number"]: row for row in rows if "pull_request" not in row}
        ready = [t for t in result["tasks"] if not set(t["flags"]) - {"check_pull_requests"}]
        for task in ready:
            qid, number = task["question"], task["issue"]
            issue = issues[number]
            introduce(qid)
            print(f"#{number}  {qid}  {printable(issue['title'])}")
            if pulls := task["pull_requests"]:
                print(
                    "  Check for overlapping work in open PRs " + ", ".join(f"#{n}" for n in pulls)
                )
            if parent := task["builds_on"]:
                print(f"  Builds on {parent} [{task['read_first'][-1]['status']}]")
            if task["type"] == "expansion":
                print(f"  Screened question · {task['field']} · {printable(task['text'])}")
                print(
                    f"  Map only this question in data/topics/{qid.split('/')[0]}.json. Leave it unanswered."
                )
            elif scope := section(issue["body"], "Assignment"):
                print("  " + printable(scope))
            if prior := task["responds_to"]:
                print(f"  Follow-up to {prior}. Add --responds-to {prior} when drafting.")
            if task["specialist"]:
                print("  Specialist review required.")
            if duration := task["minutes"]:
                print(f"  Estimated time · {duration} min")
            n = task["comments"]
            print(f"  {task['url']}  ·  {n} comment{'s' if n != 1 else ''}")
        if ready:
            print("Read the full issue, comments and linked PRs before claiming work.")
            return
        print("No matching unassigned ready issue. Check current work on GitHub.")
        if hints := result.get("issues"):
            print("Matching issue numbers to inspect · " + ", ".join(f"#{n}" for n in hints))
    print("Local questions (no claim or issue status implied)")
    targets = {q["id"]: q for q in result["questions"]}
    index = knowledge.index(content)
    for qid, node in targets.items():
        introduce(qid)
        parent = node["builds_on"]
        if parent and parent not in targets:
            print(f"  Builds on {parent} [{index[parent]['status']}]")
        indent = "  " * min(node["depth"], 5)
        print(f"{indent}{qid}  [{node['status']}]  {printable(node['text'])}")
    if not targets:
        if exact := requested_id(phrase, content["topics"]):
            introduce(exact)
            print(f"No mapped question with ID {exact}. Check other IDs and proposals first.")
            return
        print("No local match. See the area proposal in AGENTS.md.")


def draft(content, args):
    question = dict(questions(content)).get(args.question)
    require(question, f"unknown question {args.question}")
    require(args.issue > 0, "provide a positive GitHub issue number")
    name = slug(args.id)
    path = ROOT / "data" / "findings" / (name + ".json")
    reader = ROOT / "data" / "guides" / path.name
    if reader.exists() or path.exists():
        raise FileExistsError(f"A record already exists for {name}. Pick a new ID.")
    label = "calculation" if "check" in question else "summary"
    record = dict(
        id=name,
        question=args.question,
        issue=args.issue,
        kind=label,
        claim="",
        method="",
        limits="",
        sources=[dict(author="", title="", url="", locator="")],
    )
    if "check" in question:
        record["check"] = dict(question["check"], result=None)
    if args.responds_to:
        prior = content["findings"].get(args.responds_to)
        require(
            prior and prior["question"] == args.question, "select a prior finding on this question"
        )
        record.update(kind="verification", responds_to=args.responds_to)
    explanation = dict(
        id=name,
        answer="",
        background="",
        why="",
        evidence="",
        connections=[dict(topic="", reason="")],
    )
    reader.parent.mkdir(exist_ok=True)
    for dest, item in [(path, record), (reader, explanation)]:
        with dest.open("x", encoding="utf-8") as stream:
            json.dump(item, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(f"Created {dest.relative_to(ROOT)} for {question['text']}")
    if args.responds_to:
        print("Set kind to the actual outcome, such as verification, correction or disagreement.")
    print("Fill in the research record and its reader guide. See docs/records.md.")


def build(content, live=False):
    _, starting, copies = references.library(content)
    index = knowledge.index(content)
    content = dict(
        content,
        knowledge=index,
        paths=reading.outlines(content, index),
        github=github.snapshot(live),
        starting=starting,
        reading_copies=copies,
    )
    require(not SITE.is_symlink(), "unexpected _site symlink")
    if SITE.exists():
        require((SITE / ".nojekyll").is_file(), "refusing to replace an unknown _site folder")
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "site", SITE)
    (SITE / ".nojekyll").touch()
    (SITE / "atlas.json").write_text(
        json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    (SITE / "answers.json").write_text(
        json.dumps(knowledge.export(content), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Built {SITE.name} with {len(content['github']['tasks'])} issue and PR records.")


def preflight(current, base):
    """Run the same research checks locally, before an author has a PR description."""
    from review import policy

    paths = changes.diff(base)
    if any(p.startswith("data/") for p in paths):
        before = changes.tree(base)
        new = [r for key, r in current["findings"].items() if key not in before["findings"]]
        if new or any(p.startswith("data/guides/") for p in paths):
            info = {
                "title": "Local preview",
                "owner_branch": False,
                "description": f"Refs #{new[0]['issue']}" if new else "",
            }
            packet = policy.package(before, {p: (ROOT / p).read_bytes() for p in paths}, info)
            for item in packet["submission"].get("related_topics", []):
                if other := item.get("compare_with"):
                    print(
                        f"Check the link to {item['question']['id']}. "
                        f"Its explanation also points to {other['id']}."
                    )
            print("Passed the local text, graph and source registration checks.")
    elif any(references.SOURCE.fullmatch(p) for p in paths):
        require(
            len(paths) == 1 and set(paths.values()) == {"A"}, "register one new source at a time"
        )
        for path in paths:
            item = references.registration(json.loads((ROOT / path).read_text(encoding="utf-8")))
            policy.inspect_record(item)
            print(f"Source proposal for task #{item['task']}. Use Refs #{item['task']} in the PR.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    validate = commands.add_parser("validate", help="validate the atlas and optionally a PR")
    validate.add_argument("--base", help="base ref to check contribution policy against")
    validate.add_argument("--head", help="check this commit instead of the working tree")
    validate.add_argument(
        "--github", action="store_true", help="verify new issue reference via GitHub"
    )
    citations = commands.add_parser("sources", help="list URLs available to the automated reviewer")
    citations.add_argument(
        "query", nargs="?", default="", help="part of a title, URL, author or locator"
    )
    tasks = commands.add_parser("work", help="find open tasks matching a subject")
    tasks.add_argument("subject", nargs="?", default="")
    tasks.add_argument("--offline", action="store_true", help="show local questions only")
    new = commands.add_parser("new", help="create an unfilled finding without overwriting a record")
    new.add_argument("question", help="topic/question from the issue")
    new.add_argument("issue", type=int, help="issue number without #")
    new.add_argument("id", help="descriptive lower-case slug for your new record")
    new.add_argument(
        "--responds-to", metavar="FINDING", help="recheck or challenge a prior finding"
    )
    for command in ("build", "serve"):
        p = commands.add_parser(command, help=f"{command} a local copy of GitHub Pages")
        p.add_argument(
            "--github", action="store_true", help="include live issues and review receipts"
        )
        if command == "serve":
            p.add_argument("--port", type=int, default=8000)

    args = parser.parse_args()
    if args.cmd == "validate":
        require(args.base or not (args.head or args.github), "--head and --github need --base")
        current = None if args.head else load()
        if args.base:
            print(changes.check_change(args.base, args.head, current, online=args.github))
        if current:
            references.library(current)
            reading.outlines(current, knowledge.index(current))
            if args.base:
                preflight(current, args.base)
            print(summary(current))
        print("Validation passed.")
        return
    data = load()
    if args.cmd == "sources":
        for source in references.locations(data):
            if search_key(args.query) in search_key(" ".join(source.values())):
                print(
                    f"{source['title']} · {source['author']}\n  {source['url']}\n  {source['locator']}"
                )
        return
    if args.cmd == "work":
        return work(data, args.subject, args.offline)
    if args.cmd == "new":
        return draft(data, args)
    build(data, args.github)
    if args.cmd == "serve":
        handler = partial(SimpleHTTPRequestHandler, directory=str(SITE))
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print("Git failed:", e.stderr.decode(errors="replace").strip(), file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        pass
