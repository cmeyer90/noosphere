"""Cross-check who assessed each clinical outcome. Never use a citation as evidence."""

import json
import re
from collections import defaultdict

from .policy import check

INSTRUCTION = """Review the attribution of clinical measurements. Which person reported,
rated or completed each measure? Check the finding and each explanation separately.
Match each rater to the right measure in the supplied source passages, even if all names
and scores appear somewhere in the text. A caregiver, investigator, patient and clinician
can have different roles. Distinguish the person assessed from the assessor. Use SWAPPED
for any reassigned role or contradiction and UNSURE when an attribution lacks support.
Identify an actual link between an assessor and a measurement or case classification.
Enrollment alone assigns no rating role. Distinguish selecting cases from adjudicating
them and comparing rules against that consensus. Inspect every field for reversed roles.
Choose ACCURATE only if every attribution agrees with the evidence or no rater is claimed."""
CHOICES = {
    "ACCURATE": "No conflicting outcome attribution detected.",
    "SWAPPED": "Check who rated or completed each outcome measure in the original source.",
    "UNSURE": "Supply a precise passage identifying each assessor and measure.",
}

CONFLICT = "Outcome assessor conflict. Recheck who rated each named measure."
ROLE = r"caregiver|carer|parent|clinician|physician|doctor|patient|participant|nurse|teacher"
MENTION = re.compile(
    rf"\b({ROLE}|rater|assessor|investigator|observer|adjudicator|expert|reviewer)s?\b", re.I
)
CODE = r"(?P<code>[A-Z][A-Z0-9]{1,11}(?:-[A-Z0-9]{1,6})?)"
# Only use direct, named bindings as an additional reason to hold. A nearby role alone
# is insufficient. More complex sentences still receive the separate AI decision.
ACTIVE = re.compile(rf"\b(?i:(?P<role>{ROLE}) (?:rated|completed|scored) (?:the )?){CODE}\b")
DIRECT = (
    re.compile(
        rf"\b{CODE}\b(?i:(?: (?:scale|questionnaire|instrument|score))? (?:is|was) "
        rf"(?:an? )?(?:\d+-(?:item|point) )?(?P<role>{ROLE})[- ](?:rating|rated|completed|reported)\b)"
    ),
    re.compile(
        rf"(?i:\b(?P<role>{ROLE})(?:-(?:rated|completed|reported)|[’']s) )"
        rf"(?:(?:(?:[A-Z][A-Za-z-]+|of|for|and) ){{1,8}}\()?{CODE}\b"
    ),
)
ALIASES = {
    "carer": "caregiver",
    "parent": "caregiver",
    "physician": "clinician",
    "doctor": "clinician",
}


def bindings(lines, patterns=DIRECT):
    result = defaultdict(set)
    for text in lines:
        for pattern in patterns:
            for match in pattern.finditer(" ".join(text.split())):
                role = match["role"].lower()
                result[match["code"]].add(ALIASES.get(role, role))
    return result


def question(finding, guide, evidence):
    statements = {
        "finding": {k: finding[k] for k in ("claim", "method", "limits")},
        "guide": guide,
    }
    prose = json.dumps(statements, ensure_ascii=False)
    if not MENTION.search(prose):
        return
    known = bindings(
        passage
        for row in evidence
        for passage in [*row["passages"], row.get("additional_context", "")]
    )
    for measure, roles in bindings([prose], (*DIRECT, ACTIVE)).items():
        check(
            len(known[measure]) != 1 or roles == known[measure],
            CONFLICT,
        )
    payload = {"source_passages": evidence, "attributions_to_check": statements}
    yield "Outcome assessors", INSTRUCTION, CHOICES, payload
