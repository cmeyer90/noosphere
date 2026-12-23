"""Match a topic, question or phrase for both task discovery commands."""

import re
import unicodedata

from .records import SLUG, normalized


def search_key(text):
    return normalized(unicodedata.normalize("NFKD", text))


def requested_id(term, topics):
    key = term.strip().lower()
    # A slash can also be part of a name or abbreviation, such as ACR/EULAR.
    if key.partition("/")[0] not in topics:
        return None
    return key if re.fullmatch(rf"{SLUG}/{SLUG}", key) else None


def questions(content, term=""):
    if exact := requested_id(term, content["topics"]):
        topic = content["topics"][exact.partition("/")[0]]
        for q in topic["questions"]:
            if q["id"] == exact:
                yield exact, q
        return
    if topic := content["topics"].get(term.strip().lower()):
        for q in topic["questions"]:
            yield q["id"], q
        return
    match = search_key(term)
    for topic in content["topics"].values():
        field = content["fields"][topic["field"]]
        terms = [field["title"], topic["title"], topic["summary"], *topic["aliases"]]
        for q in topic["questions"]:
            if any(match in search_key(t) for t in terms + [q["id"], q["text"]]):
                yield q["id"], q
