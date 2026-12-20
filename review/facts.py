"""High-precision cross-checks for explicit dates and times, independent of the model."""

from __future__ import annotations

import calendar
import re
from datetime import date

from .policy import check

MONTHS = {
    label.casefold(): i
    for i in range(1, 13)
    for label in (calendar.month_name[i], calendar.month_abbr[i])
}
MONTHS["sept"] = 9
MONTH = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
DAY = r"\d{1,2}(?:st|nd|rd|th)?"
DATE = re.compile(
    rf"(?i)\b(?:(\d{{4}})-(\d{{2}})-(\d{{2}})|({DAY})\s+({MONTH}),?\s+(\d{{4}})|({MONTH})\s+({DAY}),?\s+(\d{{4}}))(?!\d)"
)
TIME = re.compile(
    r"(?i)(?<!\d)([012]?\d):([0-5]\d):([0-5]\d)(?:\.\d+)?\s*(UTC|GMT|Z|Greenwich Mean Time)?\b"
)


def tokens(text, *, claim=False):
    for match in DATE.finditer(text):
        parts = match.groups()
        try:
            if parts[0]:
                y, m, d = map(int, parts[:3])
            else:
                day, month, year = parts[3:6] if parts[3] else (parts[7], parts[6], parts[8])
                y = int(year)
                m = MONTHS[month.casefold().rstrip(".")]
                d = int(re.match(r"\d+", day)[0])
            day = date(y, m, d)
        except (ValueError, KeyError):
            check(not claim, "Invalid calendar date in the proposed conclusion.")
            continue
        yield day.isoformat(), match.start()
    for match in TIME.finditer(text):
        hour, minute, second, zone = match.groups()
        if claim and not zone:
            continue
        if int(hour) > 23:
            check(not claim, "Invalid time in the proposed conclusion.")
            continue
        yield f"{hour.zfill(2)}:{minute}:{second}", match.start()


def claimed(change):
    # Scope to affirmative headline statements, not the bibliography, examples,
    # historical quotations, or descriptions of a disputed claim.
    text = change["finding"]["claim"] + "\n" + change["reader_guide"]["answer"]
    return {value for value, _ in tokens(text, claim=True)}


def corroborate(expected, documents, evidence):
    missing = set(expected)
    for text, row in zip(documents, evidence, strict=True):
        if not missing:
            break
        for value, start in tokens(text):
            if value in missing:
                missing.remove(value)
                present = {v for part in row["passages"] for v, _ in tokens(part)}
                if value not in present:
                    check(
                        len(row["passages"]) < 5,
                        "Too many separate dates to check. Narrow the claim.",
                    )
                    row["passages"].append(text[max(0, start - 160) : start + 220])
    check(
        not missing,
        "An exact date or UTC time in the answer was absent from the checked source pages. Verify the date, time, citation and page number.",
    )
