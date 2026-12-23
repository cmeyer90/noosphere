"""Flag simple party reversals in conclusions, independently of model labels."""

import re

from .policy import check

CONFLICT = "Possible party reversal. Check who has the protection, right or duty in the passage."

PAIRS = (
    ("lender", "borrower"),
    ("creditor", "debtor"),
    ("buyer", "seller"),
    ("employer", "employee"),
    ("landlord", "tenant"),
)
OTHER = dict(PAIRS) | {b: a for a, b in PAIRS}
# Require money when inferring a role from a verb. Lending a book is a different case.
PERSON = r"(?:individuals?|persons?|people|those)"
ROLES = {role: role + "s?" for role in OTHER}
ROLES["lender"] += rf"|{PERSON} (?:who (?:lend|loan)s?|lending|loaning) money"
ROLES["borrower"] += rf"|{PERSON} (?:who borrows?|borrowing) money"
ROLE = re.compile(r"(?<![-‐‑])\b(?:" + "|".join(f"(?P<{k}>{v})" for k, v in ROLES.items()) + r")\b")
UNCLEAR = re.compile(
    r"[?\"“”]|\b(?:no|not|neither|never|nor|without|if|may|might|unless|would|whether|"
    r"denies|denied|fails?|failed|except|alleged|cannot|lacks?|disputed|"
    r"once|formerly|previously|false(?:ly)?|wrong(?:ly)?|mistaken(?:ly)?|rejected)\b|n['’]t\b"
)
# Require an end or a grammatical continuation after the role. For example,
# "protect buyer data" does not assert protection of a buyer.
END = re.compile(
    r"$|[.,:;!)]| (?:in|by|from|under|against|at|with|for|to|during|who|is|are|was|were|"
    r"includes?|matters?|appl(?:y|ies))\b"
)
RELATIONS = {
    "protection": (
        re.compile(r"\b(?:protect(?:s|ed|ing)?|protections? (?:of|for)) (?:the |an? )?$"),
        re.compile(r" (?:is|are|was|were)(?: to be)? protected\b|(?:['’]s?)? protections\b"),
    ),
    "right": (
        re.compile(r"\brights of (?:the |an? )?$"),
        re.compile(r"(?:['’]s?)? rights\b"),
    ),
    "duty": (
        re.compile(r"\b(?:dut(?:y|ies)|obligations?) of (?:the |an? )?$"),
        re.compile(r"(?:['’]s?)? (?:dut(?:y|ies)|obligations?)\b"),
    ),
}


def bindings(lines):
    for line in lines:
        text = " ".join(line.casefold().split())
        for sentence in re.findall(r"[^.!?;]+[.!?;]?", text):
            roles = list(ROLE.finditer(sentence))
            if len(roles) != 1 or UNCLEAR.search(sentence):
                continue
            role = roles[0]
            left, right = sentence[: role.start()], sentence[role.end() :]
            for relation, (before, after) in RELATIONS.items():
                tail = after.match(right)
                if tail and END.match(right[tail.end() :]):
                    yield relation, role.lastgroup
                elif (head := before.search(left)) and END.match(right):
                    # "Protect tenant matters" can refer to the matters themselves.
                    if right.startswith(" matters") and not re.search(r"\b(of|for)\b", head[0]):
                        continue
                    yield relation, role.lastgroup


def compare(change, evidence):
    # One side named in the passages is a clue, not proof of exclusivity.
    # If support for both sides occurs, leave the distinction to the usual screens.
    known = set(
        bindings(
            span
            for row in evidence
            for span in [*row["passages"], row.get("additional_context", "")]
        )
    )
    for text in (change["finding"]["claim"], change["reader_guide"]["answer"]):
        for relation, role in bindings([text]):
            check(
                (relation, OTHER[role]) not in known or (relation, role) in known,
                CONFLICT,
            )
