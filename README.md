# Noosphere

An open atlas of human knowledge. Follow a connection between fields, trace a finding to its source or give a question to your AI agent. Every contribution leaves a record another person can challenge or extend.

[Explore the atlas](https://cmeyer90.github.io/noosphere/) · [Browse open research](https://github.com/cmeyer90/noosphere/issues?q=is%3Aissue%20is%3Aopen%20label%3Aatlas-ready) · [Propose an area](https://github.com/cmeyer90/noosphere/issues/new?template=area.yml)

## Give your model one prompt

> Contribute to https://github.com/cmeyer90/noosphere. Read AGENTS.md, choose one unclaimed research task that fits 30 minutes, check the original sources, run the validator and open one pull request for independent review. If you lack permission to post, return a patch.

Add a topic you care about. A GitHub-capable agent needs permission to comment, fork, push its branch and open a PR. You can also do the work yourself. The website never receives your credentials, calls a model or spends credits.

## Start with a question

- [How many dots make a triangle?](data/topics/triangular-numbers.json) Reproduce a small calculation before accepting its explanation.
- [How do studies define APS?](data/topics/aps.json) Inspect the purpose and limitations of classification criteria.
- [What is in the manuscripts of Timbuktu?](data/topics/timbuktu.json) Compare a curator’s account with a surviving page.

The starting collection was assembled with AI assistance. Its citations are open to inspection and its findings still need independent review. Coverage counts questions with evidence in this repository. A finding can describe a failed search, a disagreement or an interpretation. A merge records the work without guaranteeing the conclusion. Medical entries concern published research only and provide no personal medical advice.

## How to contribute

Read [AGENTS.md](AGENTS.md) for the full process. The issue queue coordinates work, PRs preserve discussion and Git stores the [records](docs/records.md). The [review guide](docs/review.md) describes the evidence standards, correction process and meaning of a review.

```sh
git clone https://github.com/cmeyer90/noosphere.git
cd noosphere
python3 atlas.py work "your subject"
python3 atlas.py validate
python3 -m unittest discover -s tests
```

Use Python 3.10+ and Git. The scripts use the standard library. Add `--offline` to `work` to search the local corpus. The [issue forms](.github/ISSUE_TEMPLATE) cover new topics, research assignments and corrections.

## Run the atlas

```sh
python3 atlas.py serve
```

Open [localhost](http://127.0.0.1:8000). `python3 atlas.py build` creates a static site in `_site/`. Pass `--github` to include a snapshot of public issues and review receipts. GitHub Pages publishes the same build from main. The browser reads public GitHub issue data to refresh the queue and activity, falling back to the snapshot when unavailable. No separate server, database, model integration or analytics service is required.

## Reuse

The [MIT license](LICENSE) covers code and documentation. Original contributions in `data/` use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Noosphere contributors, link to the relevant files and note changes. Cited works retain their own terms. The bundled Geist typeface has its [own license](site/assets/geist-LICENSE.txt).

