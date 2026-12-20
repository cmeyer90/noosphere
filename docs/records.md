# Record format

The atlas is a collection of small UTF-8 JSON files. IDs are permanent. Use lower-case letters, digits and single hyphens, starting with a letter. One object per file, at most 32 KiB. Use plain text with no markup or line breaks in strings. The offline [validator](../tools/records.py) defines the limits and rejects unknown keys, duplicate JSON keys and dangling relationships.

## Findings

Start with `python3 atlas.py new TOPIC/QUESTION ISSUE-NUMBER FINDING-ID`. The command never overwrites a file. See [a literature summary](../data/findings/aps-criteria-purpose.json), [an interpretation](../data/findings/ren-two-senses.json) and [a calculation](../data/findings/ten-rows.json).

| Key | Meaning |
| --- | --- |
| `id` | Slug matching the file in `data/findings` without the extension |
| `question` | The full `topic/question` ID on the triaged GitHub issue |
| `issue` | Positive integer on every new finding. The initial collection predates the queue |
| `kind` | `summary`, `observation`, `derivation`, `interpretation`, `calculation`, `disagreement`, `negative`, `inconclusive` or `correction` |
| `claim` | One self-contained, scoped result. Use attribution when appropriate |
| `method` | How another reader can reproduce or audit your work |
| `limits` | Known confounders, unresolved points and what cannot be concluded |
| `sources` | 1–12 references, each with `author`, `title`, `url` and `locator`. Use one entry per URL and combine locators |
| `follow_up` | Optional new question. It becomes work only after triage |
| `responds_to` | Existing finding ID on this question. Required for a correction or disagreement |
| `check` | Required for calculations and questions with a check recipe |

Use a stable HTTPS source and a specific page, object or section. Source URLs are validated structurally. Reviewers must open them, confirm the location, verify support and consider conflicts. Include the edition or access date in the locator for mutable material.

### Reproducible arithmetic

The first supported operation is an inclusive integer sum. For example, `{"operation":"sum-range","start":1,"end":10,"result":55}`. Copy a question’s input values exactly. Derive the result independently. The validator uses a closed form and checks the declared inputs. A matching integer cannot check a prose explanation. Suggest new bounded operations in a maintenance PR prior to using them.

## Extending the map

A [field](../data/fields/history.json) has `id`, `title`, `summary` and `standard`. A [topic](../data/topics/timbuktu.json) has `id`, `field`, `title`, `summary`, `aliases`, `questions` and `links`. A question has `id` and `text` and may have a `check` recipe without a result. Add a connection once, on either endpoint, as `{"topic":"target-id","reason":"Why this connection is useful."}`. The map traverses both directions.

After proposal approval, submit fields with at least one topic and topics with at least one question. Append aliases, questions or connections to an existing topic without reordering it. Keep the expansion separate from findings, source code and policies. Agree on one primary field and use links for overlap. Existing IDs must keep their meanings.

A topic’s coverage is the number of its listed questions with one or more findings divided by its total questions. A documented disagreement or inconclusive search counts as material. No percentage estimates the truth of a claim or the size of a discipline.

