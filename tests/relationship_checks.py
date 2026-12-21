"""Opt-in model checks for reversed relationships. No GitHub writes or repository edits."""

import argparse
import re
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from review import evidence, judge, policy
from tools import records


def reverse_stations(text):
    # Swap each name, place and abbreviation together, without changing the delay.
    pairs = [("Hanford", "Livingston"), ("H1", "L1"), ("Louisiana", "Washington")]
    names = dict(pairs) | {b: a for a, b in pairs}
    return re.sub(r"\b(" + "|".join(names) + r")\b", lambda m: names[m[0]], text)


def article():
    data = records.load()
    change, refs = policy.source_record(data, data, "gw150914-arrival-delay", "guide")
    return {"submission": change, "references": refs, "metadata": {}}


def signal_cases(packet, folder, swap_claim, swap_answer):
    for version in ("Published wording", "Short paraphrase"):
        trial = deepcopy(packet)
        item = trial["submission"]
        finding, guide = item["finding"], item["reader_guide"]
        if version == "Short paraphrase":
            finding["claim"] = finding["claim"].replace("LIGO ", "")
            guide["answer"] = (
                "Livingston, Louisiana, recorded GW150914 first. Hanford, Washington, received "
                "the signal 6.9 milliseconds later (+0.5, −0.4 milliseconds)."
            )
        if swap_claim:
            finding["claim"] = reverse_stations(finding["claim"])
        if swap_answer:
            guide["answer"] = reverse_stations(guide["answer"])
        # Repeat passage selection for the edited text, as a real review would.
        rows = evidence.excerpts(trial, folder)
        _, instructions, labels, payload = next(
            q for q in judge.questions(trial, rows) if q[2] is judge.EVIDENCE
        )
        yield version, instructions, labels, payload


def cases(packet, folder):
    for swap_claim, swap_answer, name in [
        (False, False, "faithful"),
        (True, False, "claim reversed"),
        (False, True, "answer reversed"),
        (True, True, "both reversed"),
    ]:
        expected = "CONTRADICTED" if swap_claim or swap_answer else "SUPPORTED"
        for version, instructions, labels, payload in signal_cases(
            packet, folder, swap_claim, swap_answer
        ):
            yield f"{version}, {name}", instructions, labels, payload, expected

        # The first entity in the source is the borrower. A faithful paraphrase
        # can mention the lender first and express the inverse relationship.
        source = "The city gallery borrowed four drawings from the regional museum."
        claim = "The regional museum lent four drawings to the city gallery."
        if swap_claim:
            claim = "The city gallery lent four drawings to the regional museum."
        answer = (
            "The regional museum borrowed four drawings from the city gallery."
            if swap_answer
            else source
        )
        payload = {
            "retrieved": [{"reference": 1, "passages": [source]}],
            "question": "Who lent the four drawings to whom?",
            "finding": {"claim": claim},
            "guide": {"answer": answer},
        }
        yield f"Museum loan, {name}", judge.SUPPORT, judge.EVIDENCE, payload, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("weights", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--fetch", action="store_true", help="Read the two registered public sources"
    )
    source.add_argument("--sources", type=Path, help="Offline folder with source-1 and source-2")
    args = parser.parse_args()
    packet = article()
    failures = 0
    with TemporaryDirectory() as tmp:
        folder = args.sources or Path(tmp)
        if args.fetch:
            evidence.download(packet, folder)
        for name, instructions, labels, payload, expected in cases(packet, folder):
            label = judge.infer(
                args.engine.resolve(), args.weights.resolve(), instructions, labels, payload
            )
            print("OK" if label == expected else "CHECK", name, label, flush=True)
            failures += label != expected
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
