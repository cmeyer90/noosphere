"""Recreate the early state of two topics for tests that add new branches."""

from tools import records


def before_expansion():
    data = records.load()
    examples = {
        "aps": {"purpose", "populations", "comparison"},
        "graph-theory": {"bridges", "open-walk", "parallel"},
    }
    for key, names in examples.items():
        topic = data["topics"][key]
        topic["questions"] = [q for q in topic["questions"] if q["id"].split("/")[1] in names]
    for fid, finding in list(data["findings"].items()):
        if finding["question"].split("/")[0] in examples and fid not in {
            "aps-criteria-purpose",
            "konigsberg-round-trip",
        }:
            del data["findings"][fid]
            data["guides"].pop(fid, None)
    return data
