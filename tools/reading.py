"""Suggested reading order. A connection never establishes the truth of either answer."""

from pathlib import Path

from .records import parse, require


def paths(topics, branches=None):
    """Place each question once. Preserve sibling order, regardless of evidence status."""
    if branches is None:
        branches = parse(Path(__file__).with_name("branches.json").read_bytes())
    entries = {q["id"]: q for topic in topics.values() for q in topic["questions"]}
    require(branches.keys() <= entries.keys(), "reading path refers to a missing question")
    nodes = {}
    roots = {key: [] for key in topics}
    for key, question in entries.items():
        parent = question.get("builds_on", branches.get(key))
        topic = key.split("/")[0]
        if parent is None:
            roots[topic].append(key)
        else:
            require(
                type(parent) is str and parent in entries and parent.startswith(topic + "/"),
                f"invalid reading path for {key}",
            )
        nodes[key] = dict(builds_on=parent, branches=[])
    for key, node in nodes.items():
        if parent := node["builds_on"]:
            nodes[parent]["branches"].append(key)

    # There is at most one parent. Only a cycle could leave a question unreachable.
    seen = set()

    def visit(key, level):
        seen.add(key)
        nodes[key]["depth"] = level
        for child in nodes[key]["branches"]:
            visit(child, level + 1)

    result = {}
    for key, topic in topics.items():
        for root in roots[key]:
            visit(root, 1)
        result[key] = dict(
            roots=roots[key],
            questions={q["id"]: nodes[q["id"]] for q in topic["questions"]},
        )
    require(len(seen) == len(entries), "cycle in a reading path")
    return result
