"""Suggested reading order. A connection never establishes the truth of either answer."""

from .records import ROOT, keys, parse, require, slug, string
from .references import registration


def local_file(path):
    return (ROOT / path).read_bytes()


def paths(topics, branches=None):
    """Place each question once. Preserve sibling order, regardless of evidence status."""
    if branches is None:
        branches = parse(local_file("tools/branches.json"))
    entries = {q["id"]: q for topic in topics.values() for q in topic["questions"]}
    require(branches.keys() <= entries.keys(), "reading path refers to a missing question")
    nodes = {}
    roots = {key: [] for key in topics}
    for key, question in entries.items():
        parent = question.get("builds_on", branches.get(key))
        topic = key.split("/")[0]
        if key == topic + "/definition":
            require(parent is None, "a topic definition must be a starting point")
            roots[topic].insert(0, key)
        elif parent is None:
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
    reached = 0

    def visit(key, level, order):
        nodes[key]["depth"] = level
        order.append(key)
        for child in nodes[key]["branches"]:
            visit(child, level + 1, order)

    result = {}
    for key in topics:
        order = []
        for root in roots[key]:
            visit(root, 1, order)
        reached += len(order)
        result[key] = dict(roots=roots[key], questions={k: nodes[k] for k in order})
    require(reached == len(entries), "cycle in a reading path")
    return result


def outlines(data, knowledge, read=local_file):
    """Attach an attributed introduction without adding to the evidence count."""
    topics = data["topics"]
    result = paths(topics, parse(read("tools/branches.json")))
    notes = parse(read("tools/introductions.json"))
    require(notes.keys() <= topics.keys(), "introduction has no topic")
    for key, topic in topics.items():
        note = notes.get(key, {"text": topic["summary"]})
        keys(note, "text", "guide credit registration")
        require(
            not ("registration" in note and "guide" in note)
            and ("credit" not in note or "guide" in note),
            f"ambiguous introduction for {key}",
        )
        text = string(note["text"], "topic introduction", 15, 500)
        intro = {"kind": "scope", "text": text}
        definition = knowledge.get(key + "/definition")
        # Prefer a current definition. Never override disputed evidence with an older gloss.
        if definition and definition["lead"]:
            intro = dict(kind="answer", text=definition["answer"], finding=definition["lead"])
        elif definition and definition["findings"]:
            intro = dict(kind="scope", text=topic["summary"])
        elif "guide" in note:
            anchor = slug(note["guide"])
            f = data["findings"].get(anchor)
            require(f and f["question"].startswith(key + "/"), f"invalid guide for {key}")
            guide = data["guides"].get(anchor)
            if guide and knowledge[f["question"]]["lead"] == anchor:
                intro.update(kind="guide", finding=anchor)
                if "credit" in note:
                    refs = f["sources"] + guide.get("sources", [])
                    matches = [s for s in refs if s["author"] == note["credit"]]
                    if len(matches) == 1:
                        intro.update(source=matches[0])
                    else:
                        intro = dict(kind="scope", text=topic["summary"])
            else:
                intro = dict(kind="scope", text=topic["summary"])
        elif "registration" in note:
            name = slug(note["registration"])
            source = registration(parse(read(f"sources/{name}.json")))
            intro.update(kind="lead", source=source["source"])
        result[key]["introduction"] = intro

    # A suggestion can narrow an existing link. It cannot create a new one
    # or displace a destination named by the guide.
    suggestions = parse(read("tools/suggestions.json"))
    for origin, choices in suggestions.items():
        known = (
            origin.removeprefix("topic/") in topics
            if origin.startswith("topic/")
            else origin in data["findings"]
        )
        require(known and type(choices) is dict, "invalid reading suggestion")
        for target, qid in choices.items():
            require(
                target in result and type(qid) is str and qid in result[target]["questions"],
                f"invalid destination for {origin}",
            )

    # Keep the original explanation on each edge, even when two guides link
    # the same topics.
    incoming = {key: {} for key in topics}
    links = {}
    backlinks = []
    for key, path in result.items():
        for qid in path["questions"]:
            anchor = knowledge[qid]["lead"]
            guide = data["guides"].get(anchor)
            if not guide:
                continue
            links[qid] = guide["connections"]
            for link in links[qid]:
                reverse = dict(topic=key, question=qid, reason=link["reason"], finding=anchor)
                incoming[link["topic"]].setdefault(key, reverse)
                if "question" in link:
                    backlinks.append((link["topic"], link["question"], reverse))

    def destination(key, link, origin=None):
        if "question" in link:
            return dict(link, direct=True)
        target = link["topic"]
        if qid := suggestions.get(origin, {}).get(target):
            return dict(link, question=qid, suggestion="editorial")
        reciprocal = incoming[key].get(target)
        question = reciprocal["question"] if reciprocal else result[target]["roots"][0]
        return dict(link, question=question, suggestion="reciprocal" if reciprocal else "first")

    edges = {key: {} for key in topics}
    for key, path in result.items():
        for qid, node in path["questions"].items():
            if qid in links:
                fid = knowledge[qid]["lead"]
                related = [dict(destination(key, link, fid), finding=fid) for link in links[qid]]
                node["related"] = related
                for edge in related:
                    edges[key].setdefault(edge["topic"], edge)
        for target, edge in incoming[key].items():
            edges[key].setdefault(target, dict(edge, suggestion="reciprocal"))
        for link in topics[key]["links"]:
            edges[key].setdefault(link["topic"], destination(key, link, "topic/" + key))
    for key, topic in topics.items():
        for link in topic["links"]:
            back = dict(topic=key, reason=link["reason"])
            edges[link["topic"]].setdefault(key, destination(link["topic"], back))
    for key, neighbors in edges.items():
        result[key]["related"] = list(neighbors.values())
    # A question may have no guide of its own. A named link to it still has
    # an identifiable source, even when the reader follows it in reverse.
    for topic, qid, edge in backlinks:
        node = result[topic]["questions"][qid]
        adjacent = node.setdefault("related", [])
        if not any(e["question"] == edge["question"] for e in adjacent):
            adjacent.append(dict(edge, direct=True, incoming=True))
    return result
