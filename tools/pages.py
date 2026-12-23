"""Small, script-free reading pages built from the public topic packets."""

from html import escape as h

from .records import slug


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
<h3><a href="../#topic/{key}">{h(topic["title"])}</a></h3>
<p>{h(packet["introduction"]["text"])}</p>
<div class="meta">{topic["answered"]} of {topic["questions"]} answered
 · <a href="{key}.json">{h(topic["title"])} JSON</a></div>
</article>"""


def directory(site, packets):
    fields = {}
    for packet in packets:
        field = packet["field"]
        pair = field["title"], slug(field["id"])
        fields.setdefault(pair, []).append(packet)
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
