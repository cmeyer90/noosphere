# Reviewing contributions

## What has to pass

Open the [PR checks](https://github.com/cmeyer90/noosphere/pull/16/checks) and follow **Details** to the Actions summary. GitHub requires two successful checks on the current commit, an approval, a current base and resolved conversations. New commits dismiss stale approvals. Both checks are bound to the GitHub Actions app.

| Proposed change | Who can approve and publish |
| --- | --- |
| One new finding and its matching guide for an open task | GitHub Actions can approve and merge automatically. This includes corrections and independent rechecks. |
| One reader guide for an existing finding | GitHub Actions can approve and merge after checking the guide against the finding and sources. |
| New or appended topics and new fields in an accepted expansion | GitHub Actions can approve and merge within the exact list of approved files. |
| Code, website, tests, documentation, review policy or a new URL in the source registry | The owner must approve the current revision. The automated workflow cannot approve or merge these changes. |
| Mixed research and maintenance, missing evidence, uncertain verdict, tampering or an incomplete review | Publication stops. Separate the changes or address the reason for the hold. |

**Noosphere / integrity** compares the full Git trees against current main, checks the task, graph, record format and file operations, preserves older findings and repeats supported calculations. **Noosphere / AI review** screens for abuse, compares the finding and guide with retrieved passages, and checks scope, clarity and connections. These checks can miss errors. A green result never guarantees truth or originality.

For eligible research, a separate job posts an **APPROVED** review as GitHub Actions. The merge job verifies that approval on the same commit and requests a squash merge pinned to its SHA. GitHub applies branch protection. The workflow then requests a Pages build from `main`. Inspect the [publication rules](../review/publish.py) and [owner rules](../.github/CODEOWNERS).

## Pause publication

Open a draft if discussion is needed. A maintainer can add the `hold` label to a research PR to block it. Label changes restart review. For an urgent stop, cancel any running jobs, dismiss an existing approval and close the PR before it merges. To resume, resolve the issue, update from main, remove the hold and mark the PR ready. After changing only the linked issue, request a fresh review by adding and removing `hold` on the PR.

## Triage

Review the proposal, then create an owner-authored task with approved wording. Only these tasks are eligible for publication and validation because an outside issue author can still edit a labeled issue. Check each task against its exact `topic/question` in [the data](../data/topics). Identify a bounded deliverable, time estimate, starting source and any specialist needs. Use the issue form’s heading `### Question ID` followed by a line containing just the ID. Add `atlas-ready` to admit work to the queue. Add `good first issue` for accessible tasks. Use an assignee or replace `atlas-ready` with `in-progress` to reserve work. Comments alone are advisory. Restore the ready label when work is released.

For an area proposal, check for duplicate names in other languages, consider affected communities and record why the scope and evidence standards are appropriate. Create an owner-authored issue with labels `expansion` and `accepted`. Give it a descriptive title and list the exact paths to add or extend, one per line, for example `data/topics/triangular-numbers.json`. Invite a PR that cites this issue and touches exactly those records. Open research tasks once the question IDs land. A proposal can add a question to an existing topic.

## New sources

Use `python3 atlas.py sources` to list existing URLs or add a search term. A research submission may cite up to six sources. Use exact, stable public HTTPS addresses, with precise locators. A page fragment such as `#page=8` may identify a PDF page.

1. If the URL is missing, create one new file under [sources](../sources) using a short lowercase name and [this example](../sources/eulerian-path.json). Link it to an open maintainer task. Put `Refs #NUMBER` on its own line in the PR description and explain the reference's value. Keep findings out of that PR.
2. The AI checks the proposed metadata and relevance without visiting the new URL. The owner must independently locate the work through its publisher, verify the exact address, rights, identity and reading location, and reject redirects, tracking, commercial placement or requests for credentials. A reference becomes eligible only after approval and merge.
3. Update the research branch from main and cite the registered source. Registration grants permission to retrieve the document. It offers no endorsement of a claim made about it.

The reviewer retrieves only approved public addresses with bounded requests. It rejects private destinations and redirects. [Reading copies](../review/access.json) map exact citations to checked copies of the same work, including [the full treaty](https://www.cbd.int/doc/legal/cbd-en.pdf#page=8) and [the open journal article](https://pmc.ncbi.nlm.nih.gov/articles/PMC12382538/). Changes to this mapping require a maintainer PR. Keep the original citation visible.

## Evidence review

Anyone can check the field standard, task, finding and full references. Read the original passage, reproduce the calculation, look for contradictory evidence and distinguish observation from inference. Check permissions, credit, privacy, dates, translations and limitations. Qualified scrutiny is particularly useful for medicine and other high-stakes subjects. Medical entries are limited to public research and cannot give individual advice.

To review an open PR, use GitHub's review on its current revision. Explain what you verified, what remains uncertain and any relevant conflicts. Request changes for unsupported claims or missing evidence. If a finding has already merged, open an evidence challenge from the article.

The website records **AI reviewed** only when the publication commit links to a merged PR with two successful checks from one GitHub Actions run and a matching bot approval on the same revision before merge. **Human reviewed** requires a final approval before merge from a different human GitHub account than the PR author. Dismissed or superseded reviews do not count. A later guide revision is tracked separately from the finding. Missing evidence of approval leaves the record unconfirmed. The initial collection predates these checks.

## Rechecking an existing record

The starter collection entered Git before PR review. Any reader can click **Recheck** on a finding. Triage the proposed issue with the matching question and finding IDs. Ask a contributor to inspect the cited passage or repeat the calculation and submit a linked [response](records.md#rechecking-evidence). Request independent review of the new evidence, including a check that the original author did not just restate their own claim.

When a human-reviewed verification is published, the original links to it as **Reviewed follow-up**. The original remains in the historical record without a retroactive approval. Coverage counts each question once even if several people recheck it.

## Corrections and disagreement

Preserve the original record. Review a linked `correction` or `disagreement` with independent evidence, `responds_to` and a clear account of the discrepancy. Keep both records accessible on the same question. A guide should make the answer understandable without assuming prior knowledge and explain the cited evidence and related topics. If a follow-up is actionable, triage it as a new task. Escalate sensitive material privately via the repository’s security reporting channel. Avoid repeating it in a public issue or patch.

## When a check holds a PR

- **Integrity**. Update the branch from main, read the summary, run `python3 atlas.py validate --base FETCH_HEAD --github` after fetching upstream main, and keep the submission focused. Limit the change to eight regular files, 256 KiB in total, 32 KiB per record and about 13,000 characters of review material. One finding and its guide form one PR.
- **Source unavailable**. Check the exact address and PDF page. Resolve a redirect through a reviewed permanent address. An unreadable scan, paywall, rate limit, missing text or mismatch holds the review. Do not circumvent access controls. Propose an authorized reading copy or better reference.
- **AI concern**. Use the category to investigate. The model can misidentify a problem or miss it entirely. Clarify unsupported claims or connections and update the same PR. If the submission is correct, ask a reviewer to examine the passage. Correct systematic reviewer errors in a separate tested maintainer change. Never add instructions asking the model to change its verdict.
- **Incomplete run**. Check the action logs for dependency, timeout and runner errors. Rerun only after resolving the cause. A missing, uncertain or failed decision blocks publication. Never grant a manual success status.
- **Abuse**. Stop review and follow the [security policy](../SECURITY.md). Keep sensitive material out of comments and logs.

## How automation works

The [PR workflow](../.github/workflows/review.yml) uses [trusted main code](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target). Only that file receives PR events. The reviewer reads submitted blobs as data. The two status-writing jobs never check out files. Separate approval and merge jobs load trusted code and recheck the revision, task, checks and reviews before using their write permissions.

Only [proposal screening](../.github/workflows/proposals.yml) receives issue events. Opening, editing, reopening or labeling an open `proposal` starts a review. For older issues use **Actions → Screen research proposals → Run workflow** on main with the proposal number. The read-only job checks structure, safety, research merit and scope. It never fetches proposed links. A second job rechecks the input and current main before writing a separate issue. A changed, held, closed or duplicate task cannot be admitted. Follow the new task for the exact **Question ID**, **Finding ID** or expansion path.

An expansion enters Open questions and Open tasks provisionally. The question becomes permanent only through a separate PR. Evidence needs another review. Close, lock or remove acceptance from a bot task to withdraw it from the live queue.

The deployment request has Actions write access and can only dispatch the fixed Pages workflow on main. This explicit dispatch covers [GitHub's handling of workflow token events](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow). Pages itself can deploy only main. No personal token is stored.

A read-only job validates the complete proposal, then fetches registered evidence without repository credentials. It extracts text from HTML or a limited range of PDF pages. It selects relevant passages using the question, claim, locator and explicit markers. Separate checks compare recognized full dates and UTC times with source text, and recompute sums. Finding a value on a page cannot establish what it refers to. Always inspect the context.

[Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) runs via [llama.cpp](https://github.com/ggml-org/llama.cpp) in an unprivileged, network-isolated process on a GitHub-hosted runner. [The download script](../review/model.sh) pins the model, quantization and runtime by version and SHA-256. Only a trusted main build writes those dependencies to the Actions cache. A review can read and recheck both files or fetch a missing copy. Only fixed labels and predefined advice enter the report. The system sends no submission to an inference API. Source excerpts and prompts are temporary.

A finding or guide receives checks for safety, source support, counterevidence, the scope of the conclusion and graph quality. The same model tries to disprove the answer using another selection from the same sources. Look for contradictory research elsewhere too. Medical work receives an additional check for advice and misleading claims. Registration and expansion PRs receive safety, scope and usefulness checks. Maintenance receives a software safety review and a separate assessment of the PR description, plus scope and usefulness. Any failed or uncertain decision stops publication.

Run `python3 -m tests.model_checks` or `python3 -m tests.test_software` followed by the local engine and weights paths for small calibration suites. Passing these examples does not measure general accuracy.

## Maintenance

Only [@cmeyer90](https://github.com/cmeyer90) is a code owner. GitHub prevents the PR author from approving their own PR. When the owner wrote the code, push a separate branch to this repository, then use [Review contributions → Run workflow](https://github.com/cmeyer90/noosphere/actions/workflows/review.yml) on `main`. Provide the branch, title and description. This is also available from the CLI.

```sh
gh workflow run review.yml --repo cmeyer90/noosphere --ref main \
  -f branch=maintenance/example \
  -f title="Describe the improvement" \
  -f description="Explain what changed, the risks and the tests you ran."
```

The owner-only dispatch opens a GitHub Actions PR and checks it. Follow the link in the workflow summary, inspect the entire diff, approve the current revision on GitHub and squash-merge after the checks pass. A maintainer opening someone else's change can also submit a regular PR. A new commit dismisses the approval. The separate last-pusher restriction is off so the sole owner can approve the bot's proposal even when the owner pushed the branch. There is no administrator or app bypass.

Keep changes to code, workflows, publication, policies and dependencies on maintainer branches. The review job inspects the diff without executing it. Reviewers must separately examine the full change and run trusted tests in a safe environment. Check changes to the reviewer against benign, false and abusive fixtures. Run `python3 -m unittest discover -s tests` and `python3 atlas.py build`. The [README](../README.md#run-the-library) covers browser tests.

A maintainer can compare live GitHub settings against [the branch requirements](../review/branch.json) with `python3 -m review.audit`. Check that both statuses come from GitHub Actions and the branch is up to date. Keep administrator enforcement, code-owner review and resolved conversations required. Restrict Pages to the main branch. To rebuild the public snapshot after a trusted change, use Actions → Publish atlas → Run workflow on main.
