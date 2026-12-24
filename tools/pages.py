"""Small, script-free reading pages built from the public topic packets."""

from html import escape as h
from urllib.parse import urlencode

from .records import calculation, reference, slug


def document(title, summary, body, *, packet=None):
    topic = packet["topic"] if packet else None
    prefix = "../../" if topic else "../"
    file = f"../{slug(topic['id'])}.json" if topic else "../topics.json"
    interactive = prefix + ("#topic/" + slug(topic["id"]) if topic else "")
    name = "Topic" if topic else "Catalog"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self';
 img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'">
<title>{h(title)} · Noosphere</title>
<meta name="description" content="{h(summary)}">
<link rel="alternate" type="application/json" href="{file}" title="{name} data">
<link rel="icon" href="{prefix}assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}pages.css">
</head>
<body id="top">
<header>
<a class="brand" href="{prefix}topics/"><img src="{prefix}assets/mark.svg" width="31"
 height="31" alt="">Noosphere</a>
<a href="{interactive}">Interactive view</a>
</header>
<main>{body}</main>
<footer>
<a href="#top">Back to top ↑</a>
<a href="{file}">{name} JSON</a>
<a href="https://github.com/cmeyer90/noosphere#reuse">Reuse and attribution</a>
</footer>
</body>
</html>
"""


def entry(packet):
    topic = packet["topic"]
    key = slug(topic["id"])
    return f"""
<article>
<h3><a href="{key}/">{h(topic["title"])}</a></h3>
<p>{h(packet["introduction"]["text"])}</p>
<div class="meta">{topic["answered"]} of {topic["questions"]} answered
 · <a href="{key}.json">{h(topic["title"])} JSON</a></div>
</article>"""


def directory(site, packets):
    fields = {}
    titles = {q["id"]: q["question"] for p in packets for q in p["questions"]}
    for packet in packets:
        field = packet["field"]
        pair = field["title"], slug(field["id"])
        fields.setdefault(pair, []).append(packet)
        folder = site / "topics" / slug(packet["topic"]["id"])
        folder.mkdir()
        (folder / "index.html").write_text(reader(packet, titles), encoding="utf-8")
    contents = []
    sections = []
    for title, key in sorted(fields):
        rows = sorted(fields[title, key], key=lambda p: p["topic"]["title"].casefold())
        contents.append(f'<li><a href="#field-{key}">{h(title)}</a></li>')
        topics = "".join(entry(p) for p in rows)
        sections.append(f'<section><h2 id="field-{key}">{h(title)}</h2>{topics}</section>')
    intro = "Choose a field and start with a short introduction to each topic."
    body = f"""
<span class="label">{len(fields)} fields · {len(packets)} topics</span>
<h1>Topics by field</h1>
<p class="lead">{intro}</p>
<nav aria-label="Fields"><ul class="fields">{"".join(contents)}</ul></nav>
{"".join(sections)}"""
    (site / "topics" / "index.html").write_text(
        document("Topics by field", intro, body), encoding="utf-8"
    )


INTRO = {
    "answer": "Definition from a published answer",
    "guide": "Introduction from a reader guide",
    "lead": "Introduction from a reading source",
    "scope": "Topic overview",
}
STATUS = {
    "answered": "Answered",
    "contested": "Contested",
    "inconclusive": "Inconclusive",
    "multiple": "Multiple findings",
    "open": "Open question",
}


def citation(source):
    link = h(reference(source))
    return (
        f'<a href="{link}">{h(source["title"])}</a> · {h(source["author"])}'
        f"<br>{h(source['locator'])}"
    )


def sources(key, label, items, start=1):
    if not items:
        return ""
    rows = "".join(
        f'<li id="source-{key}-{i}">{citation(s)}</li>' for i, s in enumerate(items, start)
    )
    return f'<h4>{label}</h4><ol start="{start}">{rows}</ol>'


def approvals(history):
    if history.get("local"):
        return "Local changes outside the recorded review"
    results = []
    if history.get("review_lookup") == "partial":
        results.append("Automated review history incomplete")
    elif history.get("review_lookup"):
        return "Review history unavailable in this copy"
    for review in history.get("reviews", []):
        kind = []
        if review.get("reviewers"):
            kind.append("Human approval")
        if review.get("approved_by_ai") and review.get("automation"):
            kind.append("AI approval")
        if kind:
            pr = int(review["pr"])
            label = " and ".join(kind)
            results.append(
                f'<a href="https://github.com/cmeyer90/noosphere/pull/{pr}">{label} · #{pr}</a>'
            )
    return ", ".join(results) or "No independent approval recorded"


def glossary(guide):
    terms = guide.get("terms")
    if not terms:
        return ""
    rows = "".join(f"<dt>{h(t['term'])}</dt><dd>{h(t['meaning'])}</dd>" for t in terms)
    return f"<details><summary>Key terms</summary><dl>{rows}</dl></details>"


def guide_sections(key, guide):
    sections = []
    for row in guide.get("sections", []):
        refs = " · ".join(f'<a href="#source-{key}-{i}">Source {i}</a>' for i in row["cite"])
        sections.append(
            f'<h3>{h(row["heading"])}</h3><p>{h(row["text"])}</p><div class="meta">{refs}</div>'
        )
    return "".join(sections)


def details(record):
    def link(key):
        return f'<a href="#finding-{slug(key)}">{h(key)}</a>'

    notes = []
    if prior := record.get("responds_to"):
        notes.append(f"<p>Responds to {link(prior)}</p>")
    if resolved := record.get("resolves"):
        refs = ", ".join(map(link, resolved))
        notes.append(f"<p>This verification addresses these findings · {refs}</p>")
    if check := record.get("check"):
        result = calculation(check)
        if result is None:
            result = f"Sum of the integers from {check['start']} through {check['end']} = {check['result']:,}"
        notes.append(f'<p class="standard"><strong>Calculation checked</strong> · {h(result)}</p>')
    if follow := record.get("follow_up"):
        notes.append(f"<p><strong>Suggested follow-up</strong> · {h(follow)}</p>")
    return "".join(notes)


def finding(record, lead):
    guide = record["guide"] or {}
    key = slug(record["id"])
    label = "Current answer" if key == lead else "Finding"
    note = ""
    if key == lead and guide:
        note = f"""
{glossary(guide)}
<p>{h(guide["background"])}</p>
<p><strong>Why it matters</strong> · {h(guide["why"])}</p>
<p><strong>What to check</strong> · {h(guide["evidence"])}</p>
{guide_sections(key, guide)}"""
    link = record.get("permalink")
    history = record["provenance"] or {}
    raw = f'<a href="{h(link)}">Finding on GitHub</a>' if link else "Finding"
    raw += " · " + approvals(history)
    if guide:
        url = record.get("guide_permalink")
        raw += "<br>" + (
            f'<a href="{h(url)}">Reader guide on GitHub</a>' if url else "Reader guide"
        )
        raw += " · " + approvals(history.get("guide", history))
    return f"""{note}
<section id="finding-{key}">
<h3>{label} · {h(record["kind"])}</h3>
<div class="meta">Finding ID · <code>{h(key)}</code></div>
<p>{h(record["claim"])}</p>
<p><strong>Method</strong> · {h(record["method"])}</p>
<p><strong>Limits</strong> · {h(record["limits"])}</p>
{details(record)}
{sources(key, "Finding sources", record["sources"])}
{sources(key, "Reader guide sources", guide.get("sources"), len(record["sources"]) + 1)}
<div class="meta">{raw}</div>
</section>"""


def connections(edges, titles, level):
    if not edges:
        return ""
    items = []
    for edge in edges:
        topic = slug(edge["topic"])
        key = edge["question"]
        label = "Suggested question"
        if edge.get("direct"):
            label = "Links here" if edge.get("incoming") else "Named in the guide"
        else:
            basis = {
                "editorial": "Chosen for this connection",
                "reciprocal": "Its guide links back",
                "first": "First in reading order",
            }
            if hint := basis.get(edge.get("suggestion")):
                label += " · " + hint
        items.append(f"""
<li><a href="../{topic}/">{h(edge["title"])}</a>
<p>{h(edge["reason"])}</p>
<span class="meta">{label} · </span>
<a href="../{topic}/#{h(key)}">{h(titles[key])}</a></li>""")
    return f'<h{level}>Related problems</h{level}><ul class="near">{"".join(items)}</ul>'


def investigate(q):
    def search(kind, path, title):
        query = urlencode({"q": f'is:{kind} is:open "{q["id"]}"'})
        return f'<a href="https://github.com/cmeyer90/noosphere/{path}?{h(query)}">{title}</a>'

    leads = []
    for entry in q["reading_leads"]:
        origin = entry["from"]
        back = (
            "From the introduction"
            if origin == "introduction"
            else f'From <a href="#{h(origin)}">{h(origin)}</a>'
        )
        leads.append(f'<li><div class="meta">{back}</div>{citation(entry["source"])}</li>')
    sections = ""
    if leads:
        sections = f"""
<h3>Where to look</h3>
<p>These are starting points. Check how each passage bears on this question.</p>
<ul>{"".join(leads)}</ul>"""
    return f"""
<p>No finding has been published for this question yet.</p>
{sections}
<h3>Before starting work</h3>
<p>This page shows published records. Search for the question ID in
{search("issue", "issues", "open issues")} and {search("pr", "pulls", "open pull requests")}.
Check comments and linked work on the issue too. Some contributions mention only the issue number.</p>"""


def question(q, index, rows, titles):
    status = STATUS[q["status"]]
    parent = q["builds_on"]
    back = ""
    if parent:
        back = f'Builds on <a href="#{h(parent)}">{h(rows[parent]["question"])}</a>'
    answer = ""
    if q["answer"]:
        answer = f'<p class="lead">{h(q["answer"])}</p>'
    elif not q["findings"]:
        answer = investigate(q)
    else:
        answer = "<p>There is no single answer. Compare the records below.</p>"
    evidence = "".join(finding(f, q["lead"]) for f in q["findings"])
    forward = ""
    if q["branches"]:
        items = "".join(
            f'<li><a href="#{h(key)}">{h(rows[key]["question"])}</a></li>' for key in q["branches"]
        )
        forward = f"<h3>Follow-up questions</h3><ul>{items}</ul>"
    key = h(q["id"])
    return f"""
<article id="{key}" class="question">
<a class="label" href="#{key}">Question {index}</a> · {status}
<h2>{h(q["question"])}</h2>
<div class="meta">Question ID · <code>{key}</code></div>
<div class="meta">{back}</div>
{answer}{evidence}
{forward}
{connections(q["related"], titles, 3)}
<p class="meta"><a href="../../#question/{key}">Open in the interactive library</a>
 · <a href="#questions">Question list</a></p>
</article>"""


def reader(packet, titles):
    topic = packet["topic"]
    title = topic["title"]
    intro = packet["introduction"]
    credit = INTRO[intro["kind"]]
    if fid := intro.get("finding"):
        credit = f'<a href="#finding-{slug(fid)}">{credit}</a>'
    if source := intro.get("source"):
        credit += "<br>" + citation(source)
    field = packet["field"]
    rows = {q["id"]: q for q in packet["questions"]}
    toc = []
    sections = []
    for index, q in enumerate(rows.values(), 1):
        kind = "branch" if q["builds_on"] else "root"
        toc.append(
            f'<li class="{kind}"><a href="#{h(q["id"])}">{h(q["question"])}</a>'
            f' <span class="meta">· {STATUS[q["status"]]}</span></li>'
        )
        sections.append(question(q, index, rows, titles))
    linked = {edge["question"] for q in rows.values() for edge in q["related"]}
    other = [edge for edge in packet["related"] if edge["question"] not in linked]
    body = f"""
<a class="label" href="../#field-{slug(field["id"])}">{h(field["title"])}</a>
<h1>{h(title)}</h1>
<p class="lead">{h(intro["text"])}</p>
<p class="meta">{credit}</p>
<p class="standard"><strong>Evidence standard</strong> · {h(field["standard"])}</p>
<nav aria-labelledby="questions">
<h2 id="questions">Questions in reading order</h2>
<ol>{"".join(toc)}</ol>
</nav>
{"".join(sections)}
{connections(other, titles, 2)}"""
    return document(title, intro["text"], body, packet=packet)
