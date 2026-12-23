"""Small, strict record format for the atlas. No code from records is executed."""

from __future__ import annotations

import json
import re
import unicodedata
from contextlib import contextmanager
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
COLLECTIONS = ("fields", "topics", "findings", "guides")
KINDS = {
    "summary",
    "observation",
    "derivation",
    "interpretation",
    "calculation",
    "disagreement",
    "negative",
    "inconclusive",
    "correction",
    "verification",
}
SLUG = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
RECORD = re.compile(rf"data/({'|'.join(COLLECTIONS)})/({SLUG})\.json")
MAX_BYTES = 32 * 1024


class Invalid(ValueError):
    """A validation error that can be displayed directly to a contributor."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def _unique(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate key {key!r}")
        result[key] = value
    return result


def parse(content):
    require(len(content) <= MAX_BYTES, "file larger than 32 KiB")
    try:
        value = json.loads(content.decode("utf-8"), object_pairs_hook=_unique)
        require(type(value) is dict, "expected one JSON object")
        return value
    except (ValueError, RecursionError) as e:
        raise Invalid(f"invalid JSON ({e})") from e


def keys(obj, required, optional=""):
    require(type(obj) is dict, "expected an object")
    req = set(required.split())
    missing = sorted(req - obj.keys())
    extra = sorted(obj.keys() - req - set(optional.split()))
    require(not missing, f"missing {missing}")
    require(not extra, f"unknown keys {extra}")


def string(value, label, minimum=1, maximum=500):
    require(
        type(value) is str and minimum <= len(value) <= maximum,
        f"{label} must be {minimum}–{maximum} characters",
    )
    require(value.strip() == value and value.isprintable(), f"check whitespace in {label}")
    require(
        value.lower() not in {"todo", "tbd", "placeholder", "n/a", "..."}
        and not value.lower().startswith("todo:"),
        f"replace placeholder in {label}",
    )
    return value


def array(values, label, low, high):
    require(
        type(values) is list and low <= len(values) <= high,
        f"{label} must contain {low}–{high} items",
    )
    return values


def slug(value, label="id"):
    s = string(value, label, 1, 72)
    require(re.fullmatch(SLUG, s), f"invalid {label} {s!r}, use lower-case words and hyphens")
    return s


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def reference(source):
    keys(source, "author title url locator")
    string(source["author"], "source author", 2, 160)
    string(source["title"], "source title", 2, 300)
    string(source["locator"], "source locator", 3, 300)
    url = string(source["url"], "source URL", 12, 1200)
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        valid = (
            url.startswith("https://")
            and not re.search(r"[\s\\<>\"']", url)
            and "." in host
            and parts.username is None
            and parts.port in (None, 443)
            and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,63}", host)
            and not host.endswith((".internal", ".local", ".invalid", ".localhost", ".test"))
        )
        require(valid, "use an absolute public HTTPS source URL without credentials")
    except ValueError as e:
        raise Invalid(f"bad source URL: {e}") from e
    return url


def normalization(check, recipe=False):
    keys(check, "operation input" if recipe else "operation input result")
    seq = string(check["input"], "code points", 6, 35)
    require(
        re.fullmatch(r"U\+[0-9A-F]{4,6}( U\+[0-9A-F]{4,6}){0,3}", seq), "Use up to four U+ values"
    )
    numbers = [int(x[2:], 16) for x in seq.split()]
    require(max(numbers) <= 0x10FFFF, "Invalid code point")
    text = "".join(map(chr, numbers))
    require(
        all(not unicodedata.ucd_3_2_0.category(c).startswith("C") for c in text),
        "Use graphic characters assigned in Unicode 3.2 for portable replay",
    )

    def encode(value):
        return " ".join(f"U+{ord(c):04X}" for c in value)

    require(encode(text) == seq, "Use canonical code point spelling")
    result = {form: encode(unicodedata.normalize(form, text)) for form in ("NFC", "NFD")}
    if not recipe:
        require(check["result"] == result, "Normalization result differs from Python")
    return f"For {seq}, NFC gives {result['NFC']} and NFD gives {result['NFD']}."


def calculation(check, recipe=False):
    if isinstance(check, dict) and check.get("operation") == "unicode-normalization":
        return normalization(check, recipe)
    keys(check, "operation start end" if recipe else "operation start end result")
    require(check["operation"] == "sum-range", "unsupported calculation")
    lo, hi = check["start"], check["end"]
    require(
        type(lo) is int and type(hi) is int and -1000000 <= lo <= hi <= 1000000,
        "start and end must be ordered integers within ±1,000,000",
    )
    if not recipe:
        total = (hi - lo + 1) * (lo + hi) // 2
        require(
            type(check["result"]) is int and check["result"] == total,
            "calculation does not match the sum over the stated inclusive range",
        )


def guide(item, finding, topics):
    """Check the public explanation against its research record."""
    keys(item, "id answer background why evidence connections", "terms sections sources")
    string(item["answer"], "answer", 20, 420)
    for name in ("background", "why", "evidence"):
        string(item[name], name, 35, 1400)
    urls = {s["url"] for s in finding["sources"]}
    for source in array(item.get("sources", []), "additional sources", 0, 12):
        url = reference(source)
        require(url not in urls, "duplicate source in guide or finding")
        urls.add(url)
    for section in array(item.get("sections", []), "sections", 0, 12):
        keys(section, "heading text cite")
        string(section["heading"], "heading", 3, 110)
        string(section["text"], "section text", 30, 1600)
        for n in array(section["cite"], "citations", 1, 12):
            require(type(n) is int and 1 <= n <= len(urls), "unknown source number")
    for term in array(item.get("terms", []), "terms", 0, 12):
        keys(term, "term meaning")
        string(term["term"], "term", 1, 70)
        string(term["meaning"], "definition", 10, 450)
    linked = {finding["question"].split("/")[0]}
    for connection in array(item["connections"], "connections", 1, 10):
        keys(connection, "topic reason", "question")
        topic = slug(connection["topic"], "topic")
        require(topic in topics and topic not in linked, "unknown, self or duplicate connection")
        if "question" in connection:
            require(
                any(q["id"] == connection["question"] for q in topics[topic]["questions"]),
                "related question must belong to the named topic",
            )
        string(connection["reason"], "connection", 25, 440)
        linked.add(topic)


@contextmanager
def _at(group, sid, record):
    try:
        require(slug(record.get("id")) == sid, "id must match the filename")
        yield
    except Invalid as e:
        raise Invalid(f"data/{group}/{sid}.json: {e}") from e


def validate(groups):
    """Validate shapes, identities and references across a complete tree."""
    titles, questions, edges, claims = set(), {}, set(), set()
    for name in COLLECTIONS:
        require(type(groups.get(name)) is dict, f"missing collection {name}")

    def title(record):
        t = normalized(string(record["title"], "title", 2, 85))
        require(t and t not in titles, f"empty or duplicate title {t!r}")
        titles.add(t)
        string(record["summary"], "summary", 15, 350)

    for sid, item in groups["fields"].items():
        with _at("fields", sid, item):
            keys(item, "id title summary standard")
            title(item)
            string(item["standard"], "standard", 20, 450)

    prompts = set()
    for sid, t in groups["topics"].items():
        with _at("topics", sid, t):
            keys(t, "id field title summary aliases questions links")
            title(t)
            require(slug(t["field"], "field") in groups["fields"], f"unknown field for {sid}")
            aliases = array(t["aliases"], "aliases", 0, 32)
            for a in aliases:
                string(a, "alias", 1, 100)
            require(len(set(aliases)) == len(aliases), f"repeated alias in {sid}")
            for q in array(t["questions"], "questions", 1, 64):
                keys(q, "id text", "check builds_on")
                qid = string(q["id"], "question id", 3, 146)
                require(qid.startswith(sid + "/"), f"question id must start with {sid}/")
                slug(qid.split("/", 1)[1], "question suffix")
                key = normalized(string(q["text"], "question text", 10, 280))
                require(
                    qid not in questions and key and key not in prompts, f"duplicate question {qid}"
                )
                if "builds_on" in q:
                    require(not qid.endswith("/definition"), "a definition starts a topic")
                    parent = string(q["builds_on"], "parent question", 3, 146)
                    require(
                        parent.startswith(sid + "/") and parent in questions,
                        "builds_on must name an earlier question in this topic",
                    )
                if "check" in q:
                    calculation(q["check"], recipe=True)
                questions[qid] = q
                prompts.add(key)
            for link in array(t["links"], "links", 0, 40):
                keys(link, "topic reason")
                target = slug(link["topic"], "linked topic")
                require(target != sid and target in groups["topics"], f"bad link {sid} → {target}")
                string(link["reason"], "link reason", 15, 350)
                pair = tuple(sorted((sid, target)))
                require(pair not in edges, f"duplicate link {pair}")
                edges.add(pair)
    for field in groups["fields"]:
        require(
            any(t["field"] == field for t in groups["topics"].values()),
            f"{field} needs at least one topic",
        )

    for sid, f in groups["findings"].items():
        with _at("findings", sid, f):
            keys(
                f,
                "id question kind claim method limits sources",
                "issue check follow_up responds_to resolves",
            )
            qid = string(f["question"], "question", 3, 146)
            require(qid in questions, f"{sid} refers to an unknown question {qid}")
            kind = string(f["kind"], "kind")
            require(kind in KINDS, f"unknown finding kind {kind!r}")
            claim = normalized(string(f["claim"], "claim", 20, 1400))
            require(claim and claim not in claims, f"empty or duplicate claim in {sid}")
            claims.add(claim)
            string(f["method"], "method", 20, 1600)
            string(f["limits"], "limits", 15, 1000)
            urls = set()
            for source in array(f["sources"], "sources", 1, 12):
                url = reference(source)
                require(url not in urls, f"repeated source in {sid}, combine the locators")
                urls.add(url)
            if "issue" in f:
                require(type(f["issue"]) is int and 0 < f["issue"] < 10**9, "invalid issue number")
            if "follow_up" in f:
                string(f["follow_up"], "follow_up", 10, 280)
            if kind in {"correction", "disagreement", "verification"}:
                require("responds_to" in f, f"{kind} needs a responds_to finding id")
            if "responds_to" in f:
                other = slug(f["responds_to"], "responds_to")
                prior = groups["findings"].get(other)
                require(
                    other != sid and prior and prior.get("question") == qid,
                    f"{sid} must respond to a different finding on this question",
                )
            if "resolves" in f:
                ids = [slug(key) for key in array(f["resolves"], "resolves", 2, 64)]
                require(
                    kind == "verification"
                    and prior.get("kind") == "correction"
                    and other in ids
                    and sid not in ids
                    and len(ids) == len(set(ids))
                    and all(groups["findings"].get(key, {}).get("question") == qid for key in ids),
                    "A resolution must verify a correction and list distinct prior findings on this question.",
                )
            if kind == "calculation":
                require("check" in f, "calculation requires a check")
            if "check" in f:
                sentence = calculation(f["check"])
                if sentence:
                    guide_record = groups["guides"].get(sid)
                    require(isinstance(guide_record, dict), "Normalization requires a guide")
                    answer = guide_record.get("answer")
                    require(
                        all(
                            isinstance(s, str) and s.startswith(sentence)
                            for s in (f["claim"], answer)
                        ),
                        f"Start the claim and guide answer with {sentence}",
                    )
            recipe = questions[qid].get("check")
            if recipe:
                require(
                    "check" in f and all(f["check"].get(k) == v for k, v in recipe.items()),
                    f"calculation inputs must match {qid}",
                )

    for sid, item in groups["guides"].items():
        with _at("guides", sid, item):
            require(sid in groups["findings"], "guide must correspond to an existing finding")
            guide(item, groups["findings"][sid], groups["topics"])

    history = TopologicalSorter()
    for key, finding in groups["findings"].items():
        if "responds_to" in finding:
            history.add(key, finding["responds_to"], *finding.get("resolves", []))
    try:
        history.prepare()
    except CycleError as error:
        raise Invalid("responses form a cycle") from error
    return groups


def load(root=ROOT):
    groups = {key: {} for key in COLLECTIONS}
    d = root / "data"
    require(d.is_dir() and not d.is_symlink(), "missing data directory or unexpected symlink")
    for directory in sorted(d.iterdir()):
        require(
            directory.name in groups and directory.is_dir() and not directory.is_symlink(),
            f"unexpected directory {directory.name}",
        )
        for path in sorted(directory.iterdir()):
            require(
                RECORD.fullmatch(path.relative_to(root).as_posix())
                and not path.is_symlink()
                and path.is_file(),
                f"invalid record path {path}",
            )
            require(path.stat().st_size <= MAX_BYTES, f"{path.name} too large")
            try:
                groups[directory.name][path.stem] = parse(path.read_bytes())
            except Invalid as e:
                raise Invalid(f"{path.name}: {e}") from e
    return validate(groups)


def summary(groups):
    questions = [q for t in groups["topics"].values() for q in t["questions"]]
    findings = list(groups["findings"].values())
    return (
        f"{len(groups['fields'])} fields, {len(groups['topics'])} topics, "
        f"{len(questions)} questions, {len(findings)} findings, "
        f"{len({f['question'] for f in findings})} questions with evidence."
    )
