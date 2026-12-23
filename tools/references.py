"""The approved source list is derived from main, never from proposed research."""

from __future__ import annotations

import json
import re

from . import records

SOURCE = re.compile(rf"sources/({records.SLUG})\.json")


def registration(item):
    records.keys(item, "task source")
    records.require(type(item["task"]) is int and 0 < item["task"] < 10**9, "invalid task number")
    records.reference(item["source"])
    return item


def distinct_locations(sources):
    """Keep the first citation to each location, even on a shared page."""
    seen = set()
    for source in sources:
        key = (source["url"], source["locator"])
        if key not in seen:
            seen.add(key)
            yield source


def locations(groups, root=records.ROOT):
    """For readers, list individual passages. Registration still keys by address."""
    catalog, registrations, _ = library(groups, root)
    refs = list(catalog.values())
    refs.extend(entry["source"] for entry in registrations)
    for group in ("findings", "guides"):
        for record in groups[group].values():
            refs.extend(record.get("sources", []))
    return sorted(distinct_locations(refs), key=lambda ref: (ref["url"], ref["locator"]))


def library(groups, root=records.ROOT):
    """New addresses are registered separately before they may be cited."""
    cited = {}
    for group in ("findings", "guides"):
        for record in groups[group].values():
            for ref in record.get("sources", []):
                cited.setdefault(ref["url"].partition("#")[0], ref)
    registrations = []
    seen = set()
    folder = root / "sources"
    records.require(folder.is_dir() and not folder.is_symlink(), "missing source folder")
    for path in sorted(folder.iterdir()):
        records.require(
            SOURCE.fullmatch(path.relative_to(root).as_posix())
            and path.is_file()
            and not path.is_symlink()
            and path.stat().st_size <= records.MAX_BYTES,
            "unexpected source file",
        )
        item = registration(records.parse(path.read_bytes()))
        ref = item["source"]
        url = ref["url"].partition("#")[0]
        records.require(url not in seen, "duplicate source registration")
        seen.add(url)
        registrations.append(item)
        cited.setdefault(url, ref)
    copies = json.loads((root / "review/access.json").read_text(encoding="utf-8"))
    records.require(type(copies) is dict, "invalid list of reading copies")
    for original, copy in copies.items():
        records.require(original in cited and original != copy, "unrecognized primary source")
        new = {**cited[original], "url": copy}
        records.reference(new)
        cited.setdefault(copy.partition("#")[0], new)
    return cited, registrations, copies
