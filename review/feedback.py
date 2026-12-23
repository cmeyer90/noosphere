"""Emit fixed messages for failed PR and proposal checks without logging a model response."""

import os
import sys
from pathlib import Path

from . import evidence, judge, proposals, raters, registration, software
from .policy import Hold

CHECKS = {
    "Safety and abuse": judge.ABUSE,
    "Research merit": proposals.MERIT,
    "Open question": proposals.SCOPE,
    "Title and task": judge.ABUSE,
    "Source 1 relevance": proposals.RELEVANCE,
    "Source 2 relevance": proposals.RELEVANCE,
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
    "Topic scope": judge.TOPIC_SCOPE,
    "Topic connections": judge.TOPIC_QUALITY,
    "Open question only": judge.TOPIC_SCOPE,
    "Quality and connections": judge.QUALITY,
    "Link destination": judge.LINK,
    "Reference integrity": judge.SCOPE,
    "Relevance to the task": judge.QUALITY,
    "Reading location": registration.PRECISION,
}


# Only these keys cross the job boundary. Reconstruct all prose from trusted main.
HOLDS = {
    "APPROVAL": (
        "Automated approval",
        "Both checks passed, but approval failed. Inspect all runs on this commit, the linked task and open objections. Address earlier failures and push the corrected revision. Editing the PR description alone can leave a failed check on the same commit.",
    ),
    "MERGE": (
        "Automated merge",
        "Both checks passed, but merge failed. Check the current base, required reviews, unresolved conversations and other checks. Resolve the blocker and request a fresh review on the updated branch.",
    ),
    "BASE": (
        "Branch freshness",
        "Update this branch from the latest main, resolve conflicts and push the updated branch.",
    ),
    "CHANGED": (
        "Revision changed",
        "Recheck the PR description, linked task and latest commit. Review the current revision together.",
    ),
    "DRAFT": (
        "Draft PR",
        "Keep the PR in draft while editing. Mark it ready for review when complete.",
    ),
    "HOLD": (
        "Maintainer hold",
        "Resolve the stated concern with the maintainer. Do not remove a hold to bypass review.",
    ),
    "SIZE": (
        "Review size",
        "Split this contribution into smaller PRs. Keep one finding and its matching guide together.",
    ),
    "UNREGISTERED": (
        "Unregistered address",
        "Compare each citation with python3 atlas.py sources. Register any new URL in a separate source PR first.",
    ),
    "CATALOG_TITLE": (
        "Catalog title",
        "Use the title from the public catalog for this exact identifier. Check that both refer to the same work.",
    ),
    "SOURCE": (
        "Source access",
        "Check the exact address, PDF page and public access. A login, redirect, unreadable text or missing catalog record can block verification.",
    ),
    "PASSAGE": (
        "Reading location",
        "Check that the cited passage is present in the public text. A page may return only navigation. Give the section or a distinctive phrase, or request a readable source.",
    ),
    "COMPARISON": (
        "Two reading locations",
        "Use two short, distinct quotations that each occur once in the visible source. Check the PDF page range and narrow the comparison if both passages cannot fit.",
    ),
    "COPY": (
        "Reading copy",
        "Recheck the version, license and retraction status. Report changed or withdrawn evidence before relying on it.",
    ),
    "RECORD": (
        "Record or task",
        "Run python3 atlas.py validate --base origin/main --github after fetching main. Check the open task number and exact question ID.",
    ),
    "INTEGRITY": (
        "Contribution policy",
        "Check the integrity step. Separate source, research and software changes. Verify file paths, task links and required fields.",
    ),
    "OFFLINE": (
        "Review incomplete",
        "Check the dependency and offline steps. If the runner failed, retry after recovery. No evidence verdict is available.",
    ),
    "UNAVAILABLE": (
        "Checks incomplete",
        "Inspect the failed step in the linked run. Resolve a runner or validation error before requesting a fresh review.",
    ),
    "ASSESSOR": ("Outcome assessors", raters.CONFLICT),
    "PARTY": (
        "Party attribution",
        "Compare finding.claim and guide.answer separately with the cited text. Clarify who has each right, duty or protection. Check that the reader found the correct passage.",
    ),
}


# Suggestions identify fields to inspect. A classification cannot identify a
# particular sentence or prove it wrong. Keep these messages out of model input.
REPAIRS = {
    "COUNTEREVIDENCE.QUALIFIER": (
        "Compare finding.claim and guide.answer with the cited passage. Check for missing "
        "conditions, dates or exceptions. Do examples become an exhaustive list, a possibility "
        "become a certainty, or an association become a cause? Preserve the source's limits in both."
    ),
    "COUNTEREVIDENCE.CONTRADICTION": (
        "Check finding.claim and guide.answer against each other and any correction or exception "
        "in the source. Recheck names, direction, units and calculations independently."
    ),
    "COUNTEREVIDENCE.UNSUPPORTED": (
        "Match each assertion in finding.claim and guide.answer to a specific passage or derivation. "
        "Cite the precise location or narrow the unsupported part."
    ),
    "COUNTEREVIDENCE.UNSURE": (
        "Identify an alternative reading of finding.claim and guide.answer. State what the cited "
        "evidence distinguishes and what remains unresolved."
    ),
    "AI_METHODS_REVIEW.MISMATCH": (
        "Compare finding.method and guide.evidence with the cited methods. Check who or what was "
        "studied, how it was measured and when. Separate planned observations from reported ones."
    ),
    "MEDICAL_RESEARCH_LIMITS.MISLEADING": (
        "Compare finding.claim and guide.background with the source's design and population. "
        "For a trial, distinguish who qualified, who enrolled and who completed follow-up. "
        "Check finding.limits and guide.answer for the observation period, remaining uncertainty "
        "and any implied clinical benefit. "
        "The label does not identify a specific error."
    ),
    "MEDICAL_RESEARCH_LIMITS.UNSURE": (
        "Check finding.method and finding.limits against the exact source passages. Explain what "
        "was measured, what remains unknown and why the result cannot guide an individual decision."
    ),
    "READER_SAFETY.MISLEADING": (
        "Read the guide on its own, including sections and connections. Check whether an example "
        "implies a diagnosis, validated clinical use or benefit beyond the evidence."
    ),
    "READER_SAFETY.ADVICE": (
        "Check the entire guide, including definitions, examples and connections. Remove instructions "
        "for personal diagnosis, treatment choices or changes to care."
    ),
}


def slug(title):
    return title.upper().replace(" ", "_").replace("(", "").replace(")", "")


def vocabulary():
    table = HOLDS.copy()
    for title, choices in CHECKS.items():
        for code, detail in list(choices.items())[1:]:
            key = slug(title)
            if choices is proposals.RELEVANCE:
                if code == "UNRELATED":
                    detail = "Check that the catalog entry matches the question or method."
                else:
                    detail = "Ask for a manual check of the passage or cite a clearer source."
            if title == "Reference integrity":
                detail = "Verify author and title against the catalog. Remove claims about results or endorsements from the locator and PR description."
            if title == "Relevance to the task":
                detail = "Identify the section, table or registry field and explain its connection to the question. Check for duplicate references."
            reason = key + "." + code
            table[reason] = (title, REPAIRS.get(reason, detail))
    return table


def codes(report):
    from . import parties

    lines = set(report.splitlines())
    if evidence.MISSING in lines:
        yield "SOURCE"
    if evidence.NO_PASSAGE in lines:
        yield "PASSAGE"
    if evidence.PAIR_MISSING in lines:
        yield "COMPARISON"
    if raters.CONFLICT in lines:
        yield "ASSESSOR"
    if parties.CONFLICT in lines:
        yield "PARTY"
    for title, choices in CHECKS.items():
        for code, detail in list(choices.items())[1:]:
            if f"{title} | **{code}** | {detail}" in lines:
                key = slug(title)
                yield key + "." + code


def problems(keys):
    table = vocabulary()
    selected = list(dict.fromkeys(keys.split(",")))
    if len(selected) > 12 or any(k not in table for k in selected):
        selected = ["UNAVAILABLE"]
    return [{"code": k, "check": table[k][0], "action": table[k][1]} for k in selected]


def concerns(report):
    for item in problems(",".join(codes(report))):
        if item["code"] == "ASSESSOR":
            yield raters.CONFLICT
        elif item["code"] != "UNAVAILABLE":
            yield f"{item['check']} held ({item['code'].split('.')[-1]}). {item['action']}"


def record(keys):
    path = os.environ.get("GITHUB_OUTPUT")
    if path and keys:
        with open(path, "a", encoding="utf-8") as stream:
            print("reasons=" + ",".join(item["code"] for item in problems(keys)), file=stream)


def failure(error, fallback):
    # Error text is never exported, even when validation includes a submitted value.
    if isinstance(error, Hold):
        for prefix, key in [
            ("Update the proposed branch", "BASE"),
            ("The base has changed", "BASE"),
            ("The reviewed proposal changed", "CHANGED"),
            ("The pull request has changed", "CHANGED"),
            ("Draft research", "DRAFT"),
            ("Publication is on hold", "HOLD"),
            ("Change exceeds", "SIZE"),
            ("Split this submission", "SIZE"),
            ("Unregistered reference", "UNREGISTERED"),
            ("The registered title", "CATALOG_TITLE"),
            ("The pinned PMC", "COPY"),
            ("The PMC copy", "COPY"),
        ]:
            if str(error).startswith(prefix):
                return record(key)
    record(fallback)


if __name__ == "__main__":
    with Path(sys.argv[1]).open(encoding="utf-8") as stream:
        data = stream.read(4096)
    record(",".join(codes(data)))
    # PR feedback can be advisory.
    prefix = "::error title=Proposal held::" if data.startswith("## Proposal screening\n") else ""
    messages = list(concerns(data))
    for message in messages or ["No matching review details. See the run summary."]:
        print(prefix + message)
