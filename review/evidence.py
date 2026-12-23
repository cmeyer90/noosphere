"""Retrieve registered public sources, then read short passages in an offline process."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import subprocess
import sys
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from io import BytesIO
from itertools import islice
from pathlib import Path
from urllib.parse import urlsplit

from tools import records

from . import facts
from .policy import ROOT, Hold, address, check, registered

LIMIT = 8 * 1024 * 1024
TRIAL = re.compile(r"https://clinicaltrials\.gov/study/(NCT[0-9]{8})/?")
MAX_TEXT = 300_000
BAD_PAGE = re.compile(
    "access denied|verify you are human|just a moment[.…]|enable javascript and cookies|request blocked|checking your browser",
    re.I,
)
MISSING = (
    "A source was unavailable or unreadable. Verify the exact address, page and public access."
)
NO_PASSAGE = "No matching passage found. Check the citation and locator."
PAIR_MISSING = "Both comparison passages must be distinct, visible and within the evidence budget."
MENU = re.compile(
    r"\b(?:skip to (?:the )?(?:main )?(?:content|navigation)|main menu|menu|search|"
    r"select (?:a )?language|back to top|site map|a b c d e f)\b",
    re.I,
)
WORDS = re.compile(r"\b\w{3,}\b", re.UNICODE)
STOP_WORDS = set(
    "the and are from that how first which what were for this why does their these when with into have who has was also".split()
)


def reading_copy(url):
    mapping = json.loads((ROOT / "review/access.json").read_text(encoding="utf-8"))
    return mapping.get(address(url), url)


def fetch(url, approved):
    """No proxies, authentication, retries to other origins, redirects or URL expansion."""
    url = address(url)
    check(url in approved, "Request a source review for the new address.")
    # Exact, reviewed mappings only. Never follow an HTTP Location header.
    url = address(reading_copy(url))
    if study := TRIAL.fullmatch(url):
        return _protocol(study[1])
    if article := re.fullmatch(
        r"https://pmc\.ncbi\.nlm\.nih\.gov/articles/(PMC[1-9][0-9]{0,8})/?", url
    ):
        copies = json.loads((ROOT / "review/pmc.json").read_text(encoding="utf-8"))
        if article[1] in copies:
            return _pmc_text(article[1], copies[article[1]])
    kind, body = _read(url, LIMIT)
    return _document(kind, body)


def _pmc_text(identifier, pin):
    """Read an exact open article from the official PMC dataset, never a returned URL."""
    version = pin["version"]
    check(type(version) is int and 1 <= version <= 9999, MISSING)
    key = f"{identifier}.{version}"
    base = f"https://pmc-oa-opendata.s3.amazonaws.com/{key}/{key}"
    kind, raw = _read(base + ".json", 256 * 1024)
    check(kind in (b"200 binary/octet-stream", b"200 application/json"), MISSING)
    item = json.loads(raw)
    check(
        item.get("pmcid") == identifier
        and type(item.get("version")) is int
        and item["version"] == version
        and item.get("doi") == pin["doi"]
        and item.get("is_pmc_openaccess") is True
        and item.get("license_code") == "CC BY"
        and item.get("is_retracted") is False
        and item.get("is_manuscript") is False,
        "The PMC copy, license or retraction status needs a fresh check.",
    )
    kind, raw = _read(base + ".txt", LIMIT)
    check(kind in (b"200 binary/octet-stream", b"200 text/plain"), MISSING)
    check(sha256(raw).hexdigest() == pin["sha256"], "The pinned PMC text changed. Recheck it.")
    text = raw.decode("utf-8")
    header = text[:4096].splitlines()
    check(
        f"PMCID: {identifier}" in header
        and f"Article version: {version}" in header
        and "DOI: " + pin["doi"] in header,
        MISSING,
    )
    return escape(text, quote=False).encode()


def _protocol(identifier):
    """Read the registered study's protocol. Never treat planned outcomes as results."""
    check(re.fullmatch(r"NCT[0-9]{8}", identifier), MISSING)
    endpoint = (
        "https://clinicaltrials.gov/api/v2/studies/"
        + identifier
        + "?fields=NCTId,BriefTitle,StudyType,DesignInfo,EnrollmentInfo,MinimumAge,MaximumAge,"
        "Sex,Phase,PrimaryOutcomeMeasure,PrimaryOutcomeDescription,PrimaryOutcomeTimeFrame,"
        "LastUpdatePostDate"
    )
    kind, raw = _read(endpoint, 256 * 1024)
    check(kind == b"200 application/json", MISSING)
    protocol = json.loads(raw)["protocolSection"]
    identity = protocol["identificationModule"]
    outcomes = protocol["outcomesModule"]["primaryOutcomes"]
    check(
        identity["nctId"] == identifier
        and isinstance(outcomes, list)
        and outcomes
        and all(
            isinstance(item.get(k), str) and item[k].strip()
            for item in outcomes
            for k in ("measure", "timeFrame")
        ),
        MISSING,
    )
    keep = {
        "identificationModule": ("nctId", "briefTitle"),
        "statusModule": ("lastUpdatePostDateStruct",),
        "designModule": ("studyType", "phases", "designInfo", "enrollmentInfo"),
        "eligibilityModule": ("sex", "minimumAge", "maximumAge"),
    }
    selected = {
        group: {k: v for k, v in protocol.get(group, {}).items() if k in keys}
        for group, keys in keep.items()
    }
    selected["outcomesModule"] = {
        "primaryOutcomes": [
            {k: v for k, v in item.items() if k in ("measure", "description", "timeFrame")}
            for item in outcomes
        ]
    }
    # Parse registry text as data even if the description contains HTML characters.
    text = json.dumps({"protocolSection": selected}, ensure_ascii=False, separators=(",", ":"))
    return escape(text, quote=False).encode()


def _read(url, limit):
    """Bounded transfer for evidence, catalog checks and registration screening."""
    records.reference(
        {"url": url, "title": "Access copy", "locator": "Public copy", "author": "Noosphere"}
    )
    parts = urlsplit(url)
    host = parts.hostname
    check(parts.netloc.lower() in {host, f"{host}:443"}, MISSING)
    addresses = [
        ipaddress.IPv4Address(info[-1][0])
        for info in socket.getaddrinfo(host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
    ]
    check(addresses and all(ip.is_global and not ip.is_multicast for ip in addresses), MISSING)
    check(ipaddress.IPv4Address("168.63.129.16") not in addresses, MISSING)  # Azure VM services
    # Pin the TLS request to the checked public IP. No ambient curlrc, cookies or credentials.
    cmd = [
        "curl",
        "--disable",
        "--silent",
        "--fail",
        "--globoff",
        "--noproxy",
        "*",
        "--connect-timeout",
        "6",
        "--max-time",
        "22",
        "--max-filesize",
        str(limit),
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "--max-redirs",
        "0",
        "--resolve",
        f"{host}:443:{addresses[0]}",
        "--user-agent",
        "Noosphere-SourceCheck/1.0 (+https://github.com/cmeyer90/noosphere)",
        "--write-out",
        "\n%{http_code} %{content_type}",
        "--url",
        url,
    ]
    response = subprocess.run(cmd, capture_output=True, timeout=27, env={"PATH": "/usr/bin:/bin"})
    body, _, status = response.stdout.rpartition(b"\n")
    kind = status.partition(b";")[0].lower().strip()
    check(response.returncode == 0 and 0 < len(body) <= limit, MISSING)
    return kind, body


def _document(kind, body):
    if kind == b"200 application/pdf" or (
        kind == b"200 application/octet-stream" and body.startswith(b"%PDF-")
    ):
        check(body.startswith(b"%PDF-"), MISSING)
    else:
        check(kind in (b"200 text/html", b"200 application/xhtml+xml", b"200 text/plain"), MISSING)
    return body


class Page(HTMLParser):
    """Preserve words and accessible equation labels. Never render the document."""

    ignore = {
        "script",
        "style",
        "noscript",
        "nav",
        "footer",
        "aside",
        "svg",
        "form",
        "template",
        "iframe",
    }
    void = set("area base br col embed hr img input link meta param source track wbr".split())
    hidden_style = re.compile(
        r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!\s*important\s*)?(?:;|$)",
        re.I,
    )

    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if (
            tag in self.ignore
            or "hidden" in attrs
            or self.hidden_style.search(attrs.get("style") or "")
            or (self.ignored and tag == self.ignored[-1])
        ):
            # A nested div must not end the outer hidden div. A void element never closes.
            if tag not in self.void:
                self.ignored.append(tag)
        elif tag == "img" and not self.ignored:
            self.parts.append((attrs.get("alt") or "")[:400])

    def handle_endtag(self, tag):
        if self.ignored and self.ignored[-1] == tag:
            self.ignored.pop()

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def readable(raw, ref):
    if raw.startswith(b"%PDF-"):
        from pypdf import PdfReader

        pdf = PdfReader(BytesIO(raw))
        page = re.fullmatch(r"page=(\d{1,5})", urlsplit(reading_copy(ref["url"])).fragment)
        start = int(page[1]) - 1 if page else 0
        check(not pdf.is_encrypted and 0 <= start < len(pdf.pages), MISSING)
        end = min(len(pdf.pages), start + (2 if page else 8))
        text = " ".join(pdf.pages[i].extract_text()[:MAX_TEXT] for i in range(start, end))
    else:
        parser = Page()
        parser.feed(raw.decode("utf-8", errors="replace"))
        parser.close()
        text = " ".join(parser.parts)
    text = " ".join(text.split())[:MAX_TEXT]
    check(
        len(text) >= 140 and not BAD_PAGE.search(text[:1500]) and text.count("�") < len(text) / 100,
        MISSING,
    )
    return text


def words(text):
    return set(WORDS.findall(text.casefold())) - STOP_WORDS


def contains_detail(text, start, end, specific):
    # Keep the original left word boundary. Read one character beyond the
    # right edge so a cut through a word cannot create a shorter match.
    return any(
        match.end() <= end and match[0].casefold() in specific
        for match in WORDS.finditer(text, start, end + 1)
    )


def comparison(text, locator, marks, start, primary, budget):
    """Require two unique locations. Only return text from the retrieved document."""
    quotes = re.findall(r'"([^"“”]{5,120})"|“([^"“”]{5,120})”', locator)
    check(len(quotes) == 2 and len(re.findall(r'["“”]', locator)) == 4, PAIR_MISSING)
    offsets = []
    for straight, curly in quotes:
        phrase = straight or curly
        # Keep the page menu exclusions from ordinary passage selection.
        check(phrase.casefold() in marks and any(c.isalnum() for c in phrase), PAIR_MISSING)
        pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.I)
        hit = pattern.search(text)
        # Start one character later so overlapping occurrences count too.
        check(hit and not pattern.search(text, hit.start() + 1), PAIR_MISSING)
        offsets.append(hit.span())
    first, second = sorted(offsets)
    check(first[1] <= second[0], PAIR_MISSING)
    outside = [a for a, b in offsets if a < start or b > start + len(primary)]
    if not outside:
        return [primary]
    # Keep the original highest-ranked passage intact. Allow a second window
    # only for the other quoted location and leave the counterevidence search on.
    width = min(1800, budget - len(primary))
    check(len(outside) == 1 and width >= 320, PAIR_MISSING)
    left = max(0, min(outside[0] - min(width // 3, 160), len(text) - width))
    return [primary, text[left : left + width]]


def passages(text, submission, ref, budget):
    """Rank bounded overlapping passages. A locator is a hint, never evidence."""
    subject = submission["topic"] + " " + submission["question"]["text"]
    topic = words(subject)
    detail = words(submission["finding"]["claim"])
    locator = ref["locator"].casefold()
    keywords = words(locator)
    # Give precise markers priority over incidental matches to broad concepts.
    marks = re.findall(
        r"\(\d{1,4}[a-z]?\)|\b(?:figure|table|item|article|section|chapter|eq\.?|no\.)\s+[ivxlcdm\d.]+[a-z]?\b",
        locator,
    )
    marks.extend(re.findall(r'["“]([^"”]{5,120})["”]', locator))
    # Prefer headings over cross-references.
    titles = [
        re.compile(r"(?<![\d.])" + re.escape(n + " " + name.strip()) + r"\b")
        for n, name in re.findall(r"\bsection\s+(\d+(?:\.\d+)*)\s*[,–:]\s*([^,;:.]{3,80})", locator)
    ]
    if "item" in keywords:
        marks.extend(m[1] + "." for m in re.finditer(r"\bitem (\d+)\b", locator))
    width = min(1250, budget)
    # A dynamic page may expose only the site menu and its own title. In that
    # case broad subject matches alone cannot identify a passage to review.
    controls = set(MENU.findall(text.casefold()))
    specific = None
    if len(controls) >= 2:
        heading = " ".join(
            [subject, ref.get("title", ""), ref.get("author", ""), *sorted(controls)]
        ).casefold()
        specific = (keywords | detail) - words(heading) - {"its", "page", "section", "paragraph"}
        marks = [m for m in marks if m not in heading]
        titles = [t for t in titles if not t.search(heading)]
    candidates = []
    for start in range(0, len(text), width * 2 // 3):
        part = text[start : start + width]
        tokens = words(part)
        folded = part.casefold()
        hits = sum(mark in folded for mark in marks)
        hits += 2 * any(title.search(folded) for title in titles)
        if (
            specific is not None
            and not hits
            and not contains_detail(text, start, start + width, specific)
        ):
            continue
        score = (
            len(tokens & topic) * 2 + len(tokens & detail) + len(tokens & keywords) * 3 + hits * 20
        )
        candidates.append((score, start, part))
    ranked = sorted(candidates, key=lambda item: -item[0])
    check(ranked and ranked[0][0] > 0, NO_PASSAGE)
    if re.match(r'^compare\s+["“]', ref["locator"].strip(), re.I):
        _, start, primary = ranked[0]
        return comparison(text, ref["locator"], marks, start, primary, budget)
    # One closely matched passage per citation. Unrelated secondary matches
    # introduce noise and make it harder to detect a missing citation.
    return [ranked[0][2]]


# Search cues only.
NOTICE = re.compile(
    r"\b(retractions?|retracted|withdraw(?:n|al)|corrections?|corrigend(?:um|a)|errat(?:um|a)|superseded)\b",
    re.I,
)
CAVEAT = re.compile(
    r"\b(however|except|contrary|limitations?|uncertain|inconclusive|"
    r"failed to|no evidence|did not|does not|cannot|not significant)\b",
    re.I,
)


def counterpassage(text, selected, submission, width):
    """Seek exceptions independently of the proposed claim and citation locator."""
    topic = words(submission["topic"] + " " + submission["question"]["text"])
    best, score = "", 0
    for start in range(0, len(text), width // 2):
        chunk = text[start : start + width]
        notice = NOTICE.search(chunk)
        if not (notice or CAVEAT.search(chunk)) or any(chunk in span for span in selected):
            continue
        overlap = len(topic & words(chunk))
        rank = overlap + (10 if notice else 0)
        if overlap and rank > score:
            best, score = chunk, rank
    return best


SUITE = re.compile(
    r"https://www\.unicode\.org/Public/([0-9]+\.[0-9]+\.[0-9]+)/ucd/NormalizationTest\.txt"
)
ROW_ERROR = "Check the Unicode test version, cited line, input and both output sequences."


def normalization_row(raw, version, locator, recipe):
    lines = re.findall(r"\bline ([1-9][0-9]{0,5})\b", locator, re.I)
    check(len(lines) == 1, ROW_ERROR)
    title = f"# NormalizationTest-{version}.txt"
    header = raw[:3000].decode(errors="replace").splitlines()
    columns = "source; NFC; NFD; NFKC; NFKD"
    check(
        header and header[0] == title and any(s.strip("# ") == columns for s in header), ROW_ERROR
    )
    row = next(islice(BytesIO(raw), int(lines[0]) - 1, None), b"")
    check(len(row) <= 2048, ROW_ERROR)
    values = row.partition(b"#")[0].decode(errors="replace").strip().split(";")
    check(len(values) == 6 and not values[-1], ROW_ERROR)
    first = [" ".join("U+" + n for n in cell.split()) for cell in values[:3]]
    check(
        recipe["input"] in first and first[1:] == [recipe["result"][k] for k in ("NFC", "NFD")],
        ROW_ERROR,
    )
    try:
        records.normalization(recipe | dict(input=first[0]))
    except records.Invalid as error:
        raise Hold(ROW_ERROR) from error
    return [title, columns, ";".join(values[:3])]


def download(packet, folder):
    refs = packet["references"]
    check(len(refs) <= 6, MISSING)
    if packet["submission"]["type"] == "source":
        from .leads import matched_identifier

        check(not refs, MISSING)
        source = packet["submission"]["registration"]["source"]
        if key := matched_identifier(source):
            packet["catalog_id"] = key
            (folder / "proposal.json").write_text(json.dumps(packet), encoding="utf-8")
            print("Matched the proposed identifier and title in a public catalog.")
        elif packet.get("lane") == "research":
            # Check only this candidate. It remains ineligible for findings until merged.
            raw = _document(*_read(address(source["url"]), LIMIT))
            (folder / "candidate").write_bytes(raw)
        return
    approved = registered(records.load())
    for i, ref in enumerate(refs, start=1):
        records.reference(ref)
        raw = fetch(ref["url"], approved)
        (folder / f"source-{i}").write_bytes(raw)


def excerpts(packet, folder):
    if (
        packet.get("lane") == "research"
        and packet["submission"].get("type") == "source"
        and "catalog_id" not in packet
    ):
        readable(
            (folder / "candidate").read_bytes(), packet["submission"]["registration"]["source"]
        )
        return []
    evidence = []
    documents = []
    for i, ref in enumerate(packet["references"], start=1):
        raw = (folder / f"source-{i}").read_bytes()
        check(len(raw) <= LIMIT, MISSING)
        section = readable(raw, ref)
        documents.append(section)
        budget = 6500 // len(packet["references"])
        recipe = packet["submission"].get("finding", {}).get("check", {})
        suite = SUITE.fullmatch(ref["url"])
        vector = suite and recipe.get("operation") == "unicode-normalization"
        if vector:
            spans = normalization_row(raw, suite[1], ref["locator"], recipe)
        elif TRIAL.fullmatch(address(reading_copy(ref["url"]))):
            # Keep all primary outcomes and time frames together, or hold the review.
            check(len(section) <= budget, "Registered outcomes exceed the evidence budget.")
            spans = [section]
        else:
            spans = passages(section, packet["submission"], ref, budget)
        item = {"reference": i, "passages": spans}
        if vector:
            item["normalization"] = records.normalization(recipe)
        width = min(700, 3000 // len(packet["references"]))
        extra = counterpassage(section, spans, packet["submission"], width)
        if extra:
            item["additional_context"] = extra
        item["host"] = urlsplit(ref["url"]).hostname
        evidence.append(item)
    if evidence:
        facts.corroborate(facts.claimed(packet["submission"]), documents, evidence)
    return evidence


def main():
    folder = Path(sys.argv[1])
    try:
        packet = json.loads((folder / "proposal.json").read_text(encoding="utf-8"))
        download(packet, folder)
        print(f"Retrieved {len(packet['references'])} registered source(s) for offline inspection.")
        return 0
    except Exception as error:
        from .feedback import failure

        failure(error, "SOURCE")
        print("Source check held.", str(error) if isinstance(error, Hold) else MISSING)
        return 1


if __name__ == "__main__":
    sys.exit(main())
