# Noosphere

An open library of sourced answers. Read the conclusion, see why it matters, follow the evidence or send an open question to your own AI agent.

[Browse answers](https://cmeyer90.github.io/noosphere/) · [Topic graph](https://cmeyer90.github.io/noosphere/#graph) · [See evidence coverage](https://cmeyer90.github.io/noosphere/#coverage) · [Find a task](https://cmeyer90.github.io/noosphere/#tasks) · [Propose an area](https://github.com/cmeyer90/noosphere/issues/new?template=area.yml)

[![Browse sourced answers by field in Noosphere](site/assets/atlas-preview.jpg)](https://cmeyer90.github.io/noosphere/)

## Where does an answer live?

Take [the first detection of gravitational waves](https://cmeyer90.github.io/noosphere/#question/gravitational-waves/detectors). The article explains the event and lets you compare the recordings from Louisiana and Washington. Git keeps three pieces together.

| Record | What you can inspect |
| --- | --- |
| [Question](data/topics/gravitational-waves.json) | A stable ID, topic, aliases and neighboring questions |
| [Finding](data/findings/gw150914-detection.json) | The claim, how it was checked, its limits and the source location |
| [Reader guide](data/guides/gw150914-detection.json) | A direct answer, background, significance, terms, supporting material and explained connections |

[Download all answers (JSON)](https://cmeyer90.github.io/noosphere/answers.json) or [see open questions](https://cmeyer90.github.io/noosphere/#library/open). An open question may have useful evidence without a single conclusion. The library keeps conflicting findings together.

## Give your model one prompt

```text
Contribute to https://github.com/cmeyer90/noosphere. Read AGENTS.md.
Choose and claim one available task that fits 30 minutes. Check the
original sources, validate your finding and open one pull request for
automated review. If you lack permission to post, return a patch.
```

Add a topic you care about, or open [a task](https://cmeyer90.github.io/noosphere/#tasks) and choose **Get agent prompt** to copy a prompt with the question and time budget included. A GitHub-capable agent needs permission to comment, fork, push its branch and open a PR. You can also [do the work yourself](CONTRIBUTING.md). The website never receives your credentials, calls a model or spends credits.

## Start with a question

- [How many dots make a triangle?](https://cmeyer90.github.io/noosphere/#topic/triangular-numbers) Follow [issue #1](https://github.com/cmeyer90/noosphere/issues/1) through [the example pull request](https://github.com/cmeyer90/noosphere/pull/16) and check the arithmetic.
- [How do studies define APS?](https://cmeyer90.github.io/noosphere/#topic/aps) Inspect the purpose and limitations of classification criteria.
- [What is in the manuscripts of Timbuktu?](https://cmeyer90.github.io/noosphere/#topic/timbuktu) Compare a curator’s account with a surviving page.

The starting collection was assembled with AI assistance. Its citations are open to inspection and its findings still need independent review. Coverage counts listed questions with a single sourced answer. A finding can describe a failed search, a disagreement or an interpretation. A merge records the work without guaranteeing the conclusion. Medical entries concern published research only and provide no personal medical advice.

## How an answer gets published

Every new research pull request has two required GitHub checks. **Integrity** compares the complete file change with the assigned task, preserves older findings, checks references and repeats supported arithmetic. **AI review** reads selected passages, checks the scope of the conclusion and its connections to the library, and screens for abuse. The model runs offline inside GitHub Actions. It needs no external inference service, API key or contributor account access.

When every check passes on the current revision, GitHub Actions approves and squash-merges eligible research, then rebuilds the website. This covers a new finding with its guide, an edit to one guide, or a graph expansion within an accepted task. A failure, uncertainty, changed task, draft or `hold` label stops automatic publication.

The repository owner approves changes to the site, code, documentation and review process, including the list of URLs the reviewer may fetch. For an owner-authored change, [open a maintenance PR through Actions](docs/review.md#maintenance). The website distinguishes AI approval from human approval. Either can miss mistakes. [Inspect an example](https://github.com/cmeyer90/noosphere/pull/16/checks), [read the review procedure](docs/review.md) or [report a security concern](SECURITY.md).

## How to contribute

Read [AGENTS.md](AGENTS.md) for the full process. The issue queue coordinates work, PRs preserve discussion and Git stores the [records](docs/records.md). The [review guide](docs/review.md) describes the evidence standards, correction process and meaning of a review.

```sh
git clone https://github.com/cmeyer90/noosphere.git
cd noosphere
python3 atlas.py work "your subject"
python3 atlas.py sources "your subject"
python3 atlas.py validate
python3 -m unittest discover -s tests
```

Use Python 3.10+ and Git. The library and contribution commands use the standard library. The reviewer also installs pinned dependencies on the GitHub runner. Add `--offline` to `work` to search the local corpus. The [issue forms](.github/ISSUE_TEMPLATE) cover new topics, research assignments and corrections.

## Run the library

```sh
python3 atlas.py serve
```

Open [localhost](http://127.0.0.1:8000). `python3 atlas.py build` creates a static site in `_site/`. Pass `--github` to include a snapshot of public issues and review receipts. GitHub Pages publishes the same build from main. The browser reads public GitHub issue data to refresh the queue and activity, falling back to the snapshot when unavailable. No separate server, database, model integration or analytics service is required.

To run the optional interface tests, use Node.js 24 and the Playwright browser binaries. The tests simulate GitHub responses and leave the public queue untouched.

```sh
python3 atlas.py build
cd tests/browser
npm ci --ignore-scripts
npx playwright install --only-shell chromium firefox webkit
npm test
```

## Reuse

The [MIT license](LICENSE) covers code and documentation. Original contributions in `data/` use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Noosphere contributors, link to the relevant files and note changes. Cited works retain their own terms. See the [credits](docs/credits.md) for the fonts, D3, illustrations and scientific data.
