# Record format

The atlas is a collection of small UTF-8 JSON files. IDs are permanent. Use lower-case letters, digits and single hyphens, starting with a letter. One object per file, at most 32 KiB. Use plain text with no markup or line breaks in strings. The offline [validator](../tools/records.py) defines the limits and rejects unknown keys, duplicate JSON keys and dangling relationships.

## Findings

Start with `python3 atlas.py new TOPIC/QUESTION ISSUE-NUMBER FINDING-ID`. The command never overwrites a file. See [a literature summary](../data/findings/aps-criteria-purpose.json), [an interpretation](../data/findings/ren-two-senses.json) and [a calculation](../data/findings/ten-rows.json).

| Key | Meaning |
| --- | --- |
| `id` | Slug matching the file in `data/findings` without the extension |
| `question` | The full `topic/question` ID on the triaged GitHub issue |
| `issue` | Positive integer on every new finding. The initial collection predates the queue |
| `kind` | `summary`, `observation`, `derivation`, `interpretation`, `calculation`, `verification`, `disagreement`, `negative`, `inconclusive` or `correction` |
| `claim` | One self-contained, scoped result. Use attribution when appropriate |
| `method` | How another reader can reproduce or audit your work |
| `limits` | Known confounders, unresolved points and what cannot be concluded |
| `sources` | 1–12 references, each with `author`, `title`, `url` and `locator`. Use one entry per URL and combine locators |
| `follow_up` | Optional new question. It becomes work only after triage |
| `responds_to` | Existing finding ID on this question. Required for a verification, correction or disagreement |
| `check` | Required for calculations and questions with a check recipe |

Use a stable HTTPS source and a specific page, object or section. Source URLs are validated structurally. Reviewers must open them, confirm the location, verify support and consider conflicts. Include the edition or access date in the locator for mutable material.

For a comparison within a single document, a locator such as `Compare “First expedition” on page 3 with “Return journey” on page 4.` requests both passages. The [evidence reader](review.md#evidence-review) interprets an opening `Compare` followed by a double quote as a request for two unique locations. Use an ordinary page or section locator for a single passage.

### Rechecking evidence

To check an existing record, draft a new one using `python3 atlas.py new TOPIC/QUESTION ISSUE-NUMBER NEW-ID --responds-to PRIOR-ID`. The prior record must address the same question. An issue with a **Finding ID** must receive a response linked to that exact record. Keep the original intact.

Use `verification` when you can independently reproduce the relevant claim. Explain precisely what you confirmed and how. Use `correction` for an error, `disagreement` for a competing reading or `inconclusive` for a check that could not resolve the question. Change the draft’s default kind to match your result. Include your own claim, method, limits and citations in every case. An approval applies only to the new contribution.

A linked negative or inconclusive recheck also withholds the answer. To restore a corrected answer, submit a separate `verification` of the `correction`. Set `responds_to` to the correction ID and include a `resolves` array with every prior finding ID on this question, including the correction. Reproduce the result and address conflicting evidence. An ordinary verification leaves the dispute open. A new challenge can reopen it. Earlier records remain available.

### Reproducible arithmetic

The first supported operation is an inclusive integer sum. For example, `{"operation":"sum-range","start":1,"end":10,"result":55}`. Copy a question’s input values exactly. Derive the result independently. The validator uses a closed form and checks the declared inputs. A matching integer cannot check a prose explanation. Suggest new bounded operations in a maintenance PR prior to using them.

### Reproducible Unicode normalization

Use this `check` format for a single input.

```json
{"operation":"unicode-normalization","input":"U+0043 U+0327","result":{"NFC":"U+00C7","NFD":"U+0043 U+0327"}}
```

Begin both the claim and answer with “For U+0043 U+0327, NFC gives U+00C7 and NFD gives U+0043 U+0327.” Adapt the values to your case. Use one to four code points assigned in Unicode 3.2, excluding category C, for the input and source column. Write the hexadecimal numbers in uppercase. Cite a registered version of NormalizationTest.txt with a locator such as `line 114` for this example in 18.0.0. Python recomputes both forms. Review matches the input to one of the first three columns and both outputs to columns two and three. This checks one example only.

## Reader guides

Every new finding comes with a JSON file of the same name under `data/guides/`. See the [short example](../data/guides/ten-rows.json) or [a longer article](../data/guides/gw150914-detection.json). A guide can be improved in a separate PR without modifying the original research record.

| Key | What belongs here |
| --- | --- |
| `id` | Same ID as the finding |
| `answer` | Direct, qualified answer in at most 420 characters. Retain attribution and uncertainty |
| `background` | What the subject is, including a helpful example or definition |
| `why` | Why a reader would care and which inference the answer makes possible |
| `evidence` | How to read the source, reconstruct the reasoning or check the numbers |
| `connections` | One to ten objects with an existing `topic` ID and a precise `reason`. To link to one problem there, add its full `question` ID. Explain what the reader gains by following the link |
| `sources` | Optional additional sources for new factual context, using the finding format |
| `terms` | Optional objects with `term` and `meaning` |
| `sections` | Optional objects with `heading`, `text` and `cite`. Each citation number starts at 1, counting finding sources first and additional guide sources next |

The [builder](../tools/knowledge.py) generates an answer index. A question is `open` without findings. A single substantive finding gives it the status `answered`. A verification is linked to its original. An unresolved correction or disagreement is `contested`, several independent proposed answers are `multiple` and only negative or inconclusive records yield `inconclusive`. For these unresolved states, the exported answer is null and the findings remain available. A reviewed status is a separate signal.

## Extending the map

A [field](../data/fields/history.json) has `id`, `title`, `summary` and `standard`. A [topic](../data/topics/timbuktu.json) has `id`, `field`, `title`, `summary`, `aliases`, `questions` and `links`. A question has `id` and `text` and may have a `check` recipe without a result. Add a connection once, on either endpoint, as `{"topic":"target-id","reason":"Why this connection is useful."}`. The map traverses both directions.

After proposal approval, submit fields with at least one topic and topics with at least one question. Append aliases, questions or connections to an existing topic without reordering it. Keep the expansion separate from findings, source code and policies. Agree on one primary field and use links for overlap. Existing IDs must keep their meanings.

Coverage divides the number of questions with a single sourced answer by the number of listed questions. A disagreement or inconclusive search can preserve evidence while keeping a question open. No percentage estimates the truth of a claim or the size of a discipline.

## Reading without a checkout

[The catalog](https://cmeyer90.github.io/noosphere/topics.json) uses `noosphere-topics-1`. Each topic’s `url` gives a separate `noosphere-topic-1` document. The [bulk export](https://cmeyer90.github.io/noosphere/answers.json) remains available. Check that the `revision` fields match when combining responses. A deployment can change between requests. Local builds with `local_changes` set to true have edits beyond that commit.

1. Read `field.standard`, `introduction` and `definition.status`. An introduction can exist while the dedicated definition question is still unmapped.
2. Read `questions` in order. Each entry includes its parent, depth and branches. Look at the individual `findings` even if the question has no single answer. The `check` on a question describes a requested calculation. The same inputs appear in the bulk export. Use `html` for a direct, script-free question link and `url` for the interactive reader.
3. Check the claim, method, limits and original source locators. The guide can add its own sources. The `permalink` and `guide_permalink` point to their respective revisions when known. A guide can change independently. A null link means there is no recorded version for that content.
4. Follow the reason on a `related` link. Use its `url` to obtain the adjacent topic and `question` to locate the suggested next step. Check the live issues and pull requests before starting research.

An empty review list can mean that a lookup was unavailable. Check `provenance.review_lookup` on the finding and on any separate `provenance.guide`. Values include `offline` for a build without GitHub, `unavailable` for a failed request and `shallow` when earlier Git history is missing. For a shallow entry the permalink points to a snapshot containing the file. Its first publication and approvals remain unknown. Use a full checkout for publication history.

If `review_lookup` is `partial`, the listed human approvals are still available. A review with `automation_lookup` set to `unavailable` is missing the result of the automated checks. Check that pull request directly before drawing conclusions about AI approval.

For a question without findings, `reading_leads` in the single-topic download can suggest up to three passages from an earlier answer or the topic introduction. Each entry names its origin in `from` and supplies an exact `source`. Check the passages yourself. Their presence does not establish an answer. An empty list tells you only that the map provided no leads here.

## Reading order

A topic introduces the subject. Its first questions lead to more specific problems. A branch suggests what to read first. It does not imply that the earlier question is settled or that one conclusion proves another. Neighboring topics keep their separate links and explanations.

In [answers.json](https://cmeyer90.github.io/noosphere/answers.json), read `paths[topic].roots` in order. Look up each ID in `paths[topic].questions`. Follow `branches` for narrower questions or `builds_on` to return to a parent. Root questions have depth 1 and a null parent. Use the top-level `questions` for answers, evidence and open or contested status.

The [reading order for older questions](../tools/branches.json) is separate from the permanent records. A new question without a parent starts a separate branch. Use `topic/definition` for the question that defines the subject itself. Leave **Builds on** blank for this question. Readers see it first even when the question was added later. The agent brief follows each branch in the same order as the topic page. Run `python3 atlas.py validate` to check every branch.

When a link names a topic only, its suggested question can come from a matching [editorial suggestion](../tools/suggestions.json), a guide linking back or the first question in reading order. The `suggestion` values are `editorial`, `reciprocal` and `first`, respectively. A key such as `topic/light-fronts` can narrow a link in that topic record. A finding ID can narrow a link in its guide. These suggestions neither create new links nor override a question explicitly named by a guide.

### Agent brief

An exact `topic/question` lookup matches only that ID. For example, `python3 -m tools.brief aps/definition --offline` returns the APS introduction, field and definition question. An `open` question is already mapped and has no published finding. In `topics.aps.definition`, `unmapped` means only that the ID is absent. Search the full topic for comparable questions with other names. Online, `definition.issues` lists matching open issue numbers as hints, including proposals awaiting screening. Inspect them before starting work.

Run `python3 -m tools.brief aps --offline` to see the topic at the local commit. A topic ID limits both questions and proposed additions to that topic. For example, `ren` selects Confucian ethics even when other subjects contain words like “different”. Other searches still match terms and aliases such as 仁.

The introduction is in `topics.aps.introduction` and the ordered questions are in `questions`. A direct search such as `python3 -m tools.brief aps/populations --offline` adds `read_first` to the single matched question. It lists the definition question, if present, and each earlier step with its evidence status.

Omit `--offline` for upstream main and the live queue. A task in `tasks` has its own `read_first` even when selected with `--issue NUMBER`. Check `flags`, comments and linked PRs before choosing work. Among tasks with comparable availability, definitions come first, then tasks with shorter reading paths. An unanswered parent can help explain the next question. Never assume its answer.

### Introductions

Each path has an `introduction`. The short editorial explanations in [introductions.json](../tools/introductions.json) help a reader understand the subject before tackling a particular study or problem. They never increase coverage. Check the source before relying on a statement.

- `guide` points to a specific current finding and its guide. If the record loses its place as the single supported answer, the page falls back to the topic’s scope.
- `lead` cites a registered reading lead on a topic without a published answer. `scope` describes the subject under investigation.
- `answer` uses the current answer to a dedicated `topic/definition` question. Propose this question through the normal expansion process. If it later has competing or inconclusive findings, readers see the scope and can inspect those findings.

A topic can have an introduction even if every research question is still open. The `kind` field distinguishes these cases for software using the export.

### Related problems

When you know the specific problem, a guide can link to a question even if it has no answer. For example, a guide about choosing study populations could include this connection.

```json
{
  "topic": "clinical-trials",
  "question": "clinical-trials/timing",
  "reason": "Check when the trial was registered to see whether readers can look up the planned population before recruitment."
}
```

The question must belong to the named topic. Review uses its wording from the atlas. A current guide creates a `direct` link in its question’s path. If the destination has no link back, the map adds a return link marked `incoming`. The destination can be open. The link never supplies evidence for the answer.

If another question in the topic shares more of the explanation’s wording, local validation can suggest checking the two IDs. The reviewer compares the reason with both questions separately from its normal evidence and relevance checks. Shared words alone can neither approve nor block a contribution. The reviewer can still miss a poor link or flag a useful comparison.

Look for `related` on the selected question in a path. If it is absent or empty, use the topic’s `related` links. Each link includes the neighboring topic, a question and the original explanation. The optional `finding` identifies the guide that supplied the explanation.

For links that name only a topic, the question is a suggestion. A small set of [editorial choices](../tools/suggestions.json) takes readers to an existing problem that fits the reason. For example, a guide discussing how a study population was selected leads to the APS population question. Otherwise the map prefers the first current guide pointing back, then the first question. The export calls these suggestions `editorial`, `reciprocal` or `first`. Check the evidence for each question separately.

### Add a branch

An expansion can add a follow-up question under an existing question in the same topic. Put the earlier question ID in **Builds on** in the area proposal. Explain what becomes possible after studying the parent. Give two reading leads and a check someone else can repeat. Keep the result open.

For example, after investigating a walk that may finish away from its start, a reader might ask which endpoints are possible. A proposal for such a follow-up could lead to this entry at the end of the topic’s `questions` array.

```json
{
  "id": "graph-theory/ends",
  "text": "Which pairs of endpoints are possible for an open walk?",
  "builds_on": "graph-theory/open-walk"
}
```

Copy the exact ID, wording and parent from the screened task. Leave out `builds_on` if the task has no parent. A parent must already appear earlier in the file. This prevents cycles while preserving older questions. For a connection across topics, use the topic or reader guide links. To check an earlier finding on the same question, use `responds_to` in a research record.
