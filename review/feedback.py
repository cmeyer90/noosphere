"""Emit fixed messages for failed PR checks without logging a model response."""

import sys
from pathlib import Path

from . import judge, raters, registration, software

CHECKS = {
    "Safety and abuse": judge.ABUSE,
    "Safety and abuse (software)": software.SAFETY,
    "Title and description": judge.ABUSE,
    "Scope and integrity": judge.SCOPE,
    "Implementation and relevance": judge.QUALITY,
    "Evidence and attribution": judge.EVIDENCE,
    "Counterevidence": judge.OBJECTIONS,
    "Scope of the conclusion": judge.PRECISION,
    "AI methods review": judge.METHODS,
    "Medical research limits": judge.MEDICAL,
    "Outcome assessors": raters.CHOICES,
    "Reader safety": judge.MEDICAL,
    "Open question only": judge.SCOPE,
    "Quality and connections": judge.QUALITY,
    "Reference integrity": judge.SCOPE,
    "Relevance to the task": judge.QUALITY,
    "Reading location": registration.PRECISION,
}


def concerns(report):
    lines = set(report.splitlines())
    if raters.CONFLICT in lines:
        yield raters.CONFLICT
    for title, choices in CHECKS.items():
        for code, detail in list(choices.items())[1:]:
            if f"{title} | **{code}** | {detail}" in lines:
                yield f"{title} held ({code}). {detail}"


if __name__ == "__main__":
    with Path(sys.argv[1]).open(encoding="utf-8") as report:
        for message in concerns(report.read(4096)):
            print(message)
