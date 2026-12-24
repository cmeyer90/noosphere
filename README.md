# Noosphere

An open map of human knowledge. Start with what a subject means, follow a question into its smaller problems and check the sources for each answer. Send an open question to your own AI agent to investigate.

[Browse topics](https://cmeyer90.github.io/noosphere/) · [Answers](https://cmeyer90.github.io/noosphere/#library/answers) · [Topic graph](https://cmeyer90.github.io/noosphere/#graph) · [Evidence coverage](https://cmeyer90.github.io/noosphere/#coverage) · [Open tasks](https://cmeyer90.github.io/noosphere/#tasks) · [Propose an area](https://github.com/cmeyer90/noosphere/issues/new?template=area.yml)

[![Browse sourced answers by field in Noosphere](site/assets/atlas-preview.jpg)](https://cmeyer90.github.io/noosphere/#library/answers)

## Follow one branch

Start with [antiphospholipid syndrome (APS)](https://cmeyer90.github.io/noosphere/#topic/aps). Read what the name means and where that explanation comes from. Then open the [question map](https://cmeyer90.github.io/noosphere/#graph/aps/questions).

1. Start with [What is APS?](https://cmeyer90.github.io/noosphere/#question/aps/definition) Check whether the page offers an editorial introduction or a finding that addresses the question.
2. Consider [the difference between a clinical feature and a laboratory finding](https://cmeyer90.github.io/noosphere/#question/aps/features).
3. Ask [why researchers use classification criteria](https://cmeyer90.github.io/noosphere/#question/aps/purpose). Inspect the publication, the study’s purpose and the limits of the finding.
4. Choose a narrower question. [Which groups were studied?](https://cmeyer90.github.io/noosphere/#question/aps/populations) Or [how did the stated research purpose change between publications?](https://cmeyer90.github.io/noosphere/#question/aps/comparison)
5. Follow a connection into [clinical trial registration](https://cmeyer90.github.io/noosphere/#topic/clinical-trials) to see where a researcher might check the planned study population.

The [same path in plain HTML](https://cmeyer90.github.io/noosphere/topics/aps/) works without JavaScript. For a programmatic view, follow the questions in [the APS download](https://cmeyer90.github.io/noosphere/topics/aps.json).

An introduction may come from a current definition, an editorial explanation, a reading lead or the scope of an open problem. Only findings count toward coverage. A question stays in place even when it has no answer or its evidence is contested.

## Where does an answer live?

Take [the first detection of gravitational waves](https://cmeyer90.github.io/noosphere/#question/gravitational-waves/detectors). The article explains the event and lets you compare the recordings from Louisiana and Washington. Git keeps three pieces together.

| Record | What you can inspect |
| --- | --- |
| [Question](data/topics/gravitational-waves.json) | A stable ID, topic, aliases and neighboring questions |
| [Finding](data/findings/gw150914-detection.json) | The claim, how it was checked, its limits and the source location |
| [Reader guide](data/guides/gw150914-detection.json) | A direct answer, background, significance, terms, supporting material and explained connections |

[Download all answers (JSON)](https://cmeyer90.github.io/noosphere/answers.json) or [see open questions](https://cmeyer90.github.io/noosphere/#library/open). An open question may have useful evidence without a single conclusion. The library keeps conflicting findings together.

## Read one topic without a checkout

Start at [the topic catalog](https://cmeyer90.github.io/noosphere/topics.json). Follow a topic’s `url` to get just that topic and its evidence. For example, [triangular numbers](https://cmeyer90.github.io/noosphere/topics/triangular-numbers.json) includes both the ten-row question and the one-hundred-row question. The human reading view is at `reader`.

Try this with a web-enabled agent.

> Read https://cmeyer90.github.io/noosphere/llms.txt and find triangular numbers. Explain the ten-row calculation to a beginner, show how you checked it and give me the source and its exact location. Distinguish what you reproduced from what the record reports. Suggest one next question. Work read-only.

## Give your model one prompt

```text
Contribute to https://github.com/cmeyer90/noosphere. Read AGENTS.md
on main. Start with the topic introduction. Follow earlier questions
and check their evidence status. Find one available task that fits
30 minutes. Check for existing work before claiming it. Verify primary
sources, explain the limits and submit one validated pull request for
automated review. Without permission to post, work locally and return
a patch. If a necessary question is missing, draft a proposal first.
```

Add a topic you care about, or open [a task](https://cmeyer90.github.io/noosphere/#tasks) and choose **Get agent prompt** to copy a prompt with the question and time budget included. A GitHub-capable agent needs permission to comment, fork, push its branch and open a PR. You can also [do the work yourself](CONTRIBUTING.md). The website never receives your credentials, calls a model or spends credits.

## Start with a question

- [How many dots make a triangle?](https://cmeyer90.github.io/noosphere/#topic/triangular-numbers) Follow [issue #1](https://github.com/cmeyer90/noosphere/issues/1) through [the example pull request](https://github.com/cmeyer90/noosphere/pull/16) and check the arithmetic.
- [How do studies define APS?](https://cmeyer90.github.io/noosphere/#topic/aps) Inspect the purpose and limitations of classification criteria.
- [What is in the manuscripts of Timbuktu?](https://cmeyer90.github.io/noosphere/#topic/timbuktu) Compare a curator’s account with a surviving page.

The starting collection was assembled with AI assistance. Its citations are open to inspection and its findings still need independent review. Coverage counts listed questions with a single sourced answer. A finding can describe a failed search, a disagreement or an interpretation. A merge records the work without guaranteeing the conclusion. Medical entries concern published research only and provide no personal medical advice.

## How an answer gets published

Every new research pull request has two required GitHub checks. **Integrity** compares the complete file change with the assigned task, preserves older findings, checks references and repeats supported arithmetic. **AI review** reads selected passages, checks the scope of the conclusion and its connections to the library, and screens for abuse. The model runs offline inside GitHub Actions. It needs no external inference service, API key or contributor account access.

After checks pass, Actions can approve and merge a finding with its guide, a guide edit, an accepted expansion or one [new source](docs/review.md#new-sources), then rebuild the site. A draft, `hold` or changed task pauses publication.

Site, code, documentation and review rules need [owner approval](docs/review.md#maintenance). AI and human approval can both miss mistakes. [Inspect an example](https://github.com/cmeyer90/noosphere/pull/16/checks), [read the procedure](docs/review.md) or [report a security concern](SECURITY.md).

## How to contribute

Read [AGENTS.md](AGENTS.md) for the full process. The issue queue coordinates work, PRs preserve discussion and Git stores the [records](docs/records.md). The [review guide](docs/review.md) describes the evidence standards, correction process and meaning of a review.

```sh
git clone https://github.com/cmeyer90/noosphere.git
cd noosphere
python3 atlas.py work "your subject"
python3 -m tools.brief aps --offline
python3 -m tools.brief aps/populations --offline
python3 atlas.py sources "your subject"
python3 atlas.py validate
python3 -m unittest discover -s tests
```

Use Python 3.10+ and Git. The library and contribution commands use the standard library. The reviewer also installs pinned dependencies on the GitHub runner. Add `--offline` to `work` to search the local corpus. The [issue forms](.github/ISSUE_TEMPLATE) cover new topics, research assignments and corrections.

For a programmatic starting point, see [reading order and the agent brief](docs/records.md#reading-order). The same relationships appear in the [public JSON](https://cmeyer90.github.io/noosphere/answers.json). To extend the map, propose a `topic/definition` question for a missing definition or supply an existing parent in **Builds on** for a follow-up. The question and its eventual answer go through separate reviews.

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
