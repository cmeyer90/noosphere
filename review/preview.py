"""Inspect local review excerpts."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import changes, records

from . import evidence, policy


def preview(base):
    before = changes.tree(base)
    paths = changes.diff(base)
    changes.policy(paths, before, records.load())
    records.require(any(p.startswith("data/guides/") for p in paths), "Expected a guide change.")
    files = {p: (records.ROOT / p).read_bytes() for p in paths}
    body = ""
    for path in files:
        if path.startswith("data/findings/"):
            body = f"Refs #{records.parse(files[path])['issue']}"
    meta = {"owner_branch": False, "title": "Preview", "description": body}
    packet = policy.package(before, files, meta)
    with TemporaryDirectory() as folder:
        evidence.download(packet, Path(folder))
        rows = evidence.excerpts(packet, Path(folder))
    print("Untrusted excerpts. Local inspection only. No AI verdict.")
    for ref, row in zip(packet["references"], rows, strict=True):
        print(json.dumps(dict(row, locator=ref["locator"]), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="trusted upstream revision")
    try:
        preview(parser.parse_args().base)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
