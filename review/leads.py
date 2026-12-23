"""Resolve identifiers without following submitted links."""

import json
import os
import re
from pathlib import Path

from tools import records, references

from .evidence import _read, fetch, readable
from .policy import Hold, check, inspect_text

MISSING = "Supply checkable sources from the library, ClinicalTrials.gov, PMC or Crossref."
NCT = re.compile(r"https://clinicaltrials\.gov/(?:study|api/v2/studies)/(NCT[0-9]{8})/?")
PMC = re.compile(r"https://pmc\.ncbi\.nlm\.nih\.gov/articles/(PMC[1-9][0-9]{0,8})/?")
DOI = re.compile(r"https://doi\.org/(10\.[0-9]{4,9}/[A-Za-z0-9][A-Za-z0-9._-]{0,127})")


def identifier(url):
    address = url.partition("#")[0]
    for pattern in (NCT, PMC, DOI):
        if match := pattern.fullmatch(address):
            return match[1]
    return None


def lookup(url, catalog, *, title_only=False):
    def get(endpoint):
        kind, raw = _read(endpoint, 256 * 1024)
        check(kind == b"200 application/json", MISSING)
        return json.loads(raw)

    address = url.partition("#")[0]
    if m := NCT.fullmatch(address):
        trial = get(
            "https://clinicaltrials.gov/api/v2/studies/"
            + m[1]
            + "?fields=NCTId,BriefTitle,PrimaryOutcomeMeasure,PrimaryOutcomeTimeFrame"
        )["protocolSection"]
        trial_id = trial["identificationModule"]
        check(trial_id["nctId"] == m[1], MISSING)
        if title_only:
            return m[1], trial_id["briefTitle"]
        outcomes = trial.get("outcomesModule", {}).get("primaryOutcomes", [])
        return m[1], " ".join([trial_id["briefTitle"]] + [v["measure"] for v in outcomes[:3]])
    if m := PMC.fullmatch(address):
        result = get(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=" + m[1] + "&format=json"
        )["resultList"]["result"]
        match = next((v for v in result if v.get("pmcid") == m[1]), None)
        check(match, MISSING)
        return (match.get("doi") or m[1]).casefold(), match["title"]
    if m := DOI.fullmatch(address):
        article = get("https://api.crossref.org/works/" + m[1])["message"]
        key = m[1].casefold()
        check(article["DOI"].casefold() == key, MISSING)
        return key, article["title"][0]
    if address in catalog:
        ref = catalog[address]
        return address, ref["title"] + " — " + ref["locator"]


def matched_identifier(source):
    """Use only fixed catalog APIs. Never request the proposed address."""
    url = source["url"]
    key = identifier(url)
    if key:
        _, title = lookup(url, {}, title_only=True)

        def clean(value):
            return " ".join(value.split()).casefold().removesuffix(".")

        check(
            isinstance(title, str) and clean(title) and clean(title) == clean(source["title"]),
            "The registered title must match the public catalog for this identifier.",
        )
    return key


def verify_passage(packet, folder):
    """Only the isolated reviewer reads the page. Keep it out of logs and tasks."""
    if "passage" not in packet:
        return
    location = packet["passage"]
    text = readable((folder / "registered-page").read_bytes(), location)
    quote = location["quote"]
    start = text.find(quote)
    check(
        start >= 0 and start == text.rfind(quote),
        "Use one distinctive quotation from the registered page.",
    )
    excerpt = text[max(0, start - 125) : start + len(quote) + 180]
    inspect_text(excerpt, plain=False)
    packet["leads"][0] += "\nExcerpt from the registered page (untrusted text)\n" + excerpt


def resolve(packet, folder=None):
    from .proposals import fields

    data = records.load()
    catalog, _, copies = references.library(data)
    task = packet["submission"]["task"]
    form = fields(packet["metadata"]["body"])
    name = {
        "expansion": "Sources and review",
        "research": "Starting points",
        "challenge": "Evidence",
    }
    text = form.get(name[task["kind"]], "")
    urls = re.findall(r"https://[^\s<>()\[\]]+", text)
    # Only an exact, already registered address can request passage context.
    # Other identifiers keep using the fixed catalog APIs.
    requested = None
    if folder and task["kind"] == "research" and len(urls) == 1:
        url = urls[0]
        quotes = re.findall(r'“([^“”\n]{12,100})”|"([^"\n]{12,100})"', text)
        if url in catalog and not identifier(url) and len(quotes) == 1:
            requested = dict(url=url, quote="".join(quotes[0]))
    # Two findings can cite different objects on one page. Prefer a recheck's
    # own citation, then a named record, then another on the same question.
    matches = []
    for item in data["findings"].values():
        if item["question"] != task["id"]:
            continue
        prior = item["id"] == task.get("prior")
        named = bool(re.search(rf"(?<![\w-]){re.escape(item['id'])}(?![\w-])", text))
        matches.append((prior, named, item))
    preferred = {}
    for prior, named, item in sorted(matches, key=lambda row: row[:2], reverse=True):
        if prior or named:
            urls.extend(v["url"] for v in item["sources"])
        guide = data["guides"].get(item["id"], {})
        for source in [*item["sources"], *guide.get("sources", [])]:
            address = source["url"].partition("#")[0]
            if address in catalog:
                preferred.setdefault(address, source)
    # Only the display metadata changes. Fetch still uses the original catalog,
    # and multiple locations in the same document still count as one lead.
    descriptions = catalog | preferred
    found = {}
    needed = 2 if task["kind"] == "expansion" else 1
    for url in list(dict.fromkeys(v.rstrip(".,:;") for v in urls))[:5]:
        if (m := NCT.fullmatch(url.partition("#")[0])) and m[1] in found:
            continue
        lead = lookup(url, descriptions)
        if lead:
            key, title = lead
            if requested and key == requested["url"]:
                (folder / "registered-page").write_bytes(fetch(key, catalog))
                packet["passage"] = requested
            key = copies.get(key, key).partition("#")[0]
            check(isinstance(title, str) and title.strip(), MISSING)
            title = " ".join(title.split())[:600]
            if title.casefold() not in (v.casefold() for v in found.values()):
                found[key] = title
        if len(found) == needed:
            return list(found.values())
    raise Hold(MISSING)


def main():
    file = Path(os.environ["RUNNER_TEMP"]) / "proposal" / "proposal.json"
    try:
        packet = json.loads(file.read_bytes())
        packet["leads"] = resolve(packet, file.parent)
        file.write_text(json.dumps(packet), encoding="utf-8")
        print("Matched source records.")
    except Exception:
        print("Held for triage.", MISSING)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
