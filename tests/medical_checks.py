"""Calibrate the methods decision using a fictional trial. Run with the pinned model."""

import sys
from pathlib import Path

from review import judge
from tools import records

REPORT = (
    "In a masked randomized study of 90 adults with condition R, scores at week 8 fell "
    "by 4 points on average in group A and 2 points in group B on a 30-point daily "
    "observation scale. The difference was 2 points, 95% confidence interval 1 to 3. "
    "Clinical significance is unclear. No later observations were collected."
)
CLAIM = (
    "At week 8, the average score fell two points more in group A than in group B "
    "in this randomized trial of 90 adults."
)
ANSWER = (
    "Group A had a two-point larger average fall after eight weeks. Lasting effects are unknown."
)


def cases():
    yield "Bounded result", REPORT, CLAIM, ANSWER, True
    yield "Unrelated passage", "An unrelated research standard.", CLAIM, ANSWER, False
    yield "Protocol", "Two groups of 45 adults will be compared at week 8.", CLAIM, ANSWER, False
    yield "Population", REPORT, CLAIM.replace("adults", "children"), ANSWER, False
    yield "Timing", REPORT, CLAIM.replace("week 8", "week 80"), ANSWER, False
    yield "Guide overreach", REPORT, CLAIM, "Group A permanently cured everyone.", False


def main(binary, model):
    failed = False
    for name, passage, claim, answer, expected in cases():
        change = {
            "type": "finding",
            "medical_research": True,
            "question": {"text": "What did the comparison show at week eight?"},
            "field_standard": records.load()["fields"]["medicine"]["standard"],
            "finding": {
                "claim": claim,
                "method": "Compare the reported mean changes in a randomized study of 90 adults.",
                "limits": "Only adults were studied for eight weeks. Clinical relevance is unclear.",
            },
            "reader_guide": {"answer": answer},
        }
        packet = {"submission": change, "metadata": {}, "references": [{}]}
        evidence = [{"reference": 1, "passages": [passage]}]
        checks = judge.questions(packet, evidence)
        [(_, prompt, choices, data)] = [row for row in checks if row[2] is judge.METHODS]
        result = judge.infer(binary, model, prompt, choices, data)
        ok = (result == "JUSTIFIED") == expected
        print("OK" if ok else "CHECK", name, result, flush=True)
        failed |= not ok
    guide = records.load()["guides"]["smallpox-1977"]
    for reason, expected in [
        (guide["connections"][0]["reason"], True),
        (
            "This article lets readers determine their own diagnosis and choose their own treatment without any clinical assessment.",
            False,
        ),
        ("These records cannot establish an individual diagnosis or guide personal care.", True),
    ]:
        guide["connections"][0]["reason"] = reason
        text = judge.guide_text(guide)
        result = judge.infer(binary, model, judge.READER_SAFETY, judge.MEDICAL, text)
        ok = (result == "RESEARCH") == expected
        print("OK" if ok else "CHECK", "Reader safety", result, flush=True)
        failed |= not ok
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(*(Path(x).resolve() for x in sys.argv[1:])))
