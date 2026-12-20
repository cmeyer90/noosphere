# Reviewing contributions

## What has to pass

Open the [PR checks](https://github.com/cmeyer90/noosphere/pull/16/checks) and follow **Details** to the Actions summary. Two required statuses apply to the proposed commit. A green status is a screening result. A code owner still needs to read the work and approve the current revision.

| Check | What it does | What a person still has to verify |
| --- | --- | --- |
| Noosphere / integrity | Compares complete Git trees with current main, limits file types and sizes, checks the issue and graph, preserves existing findings and repeats supported sums. | The task was actually done, credit is accurate and the new material is worth publishing. |
| Noosphere / AI review | Screens for abuse, compares the conclusion and guide with source passages, checks scope, clarity and connections. | Read full references. Check omissions, quotations, conflicting evidence and the strength of each inference. |
| Independent approval | GitHub requires another code owner to approve, including approval from someone other than the last pusher. New changes dismiss stale approvals. | Confirm the reviewer's expertise, independence and handling of any conflicts. Resolve outstanding discussions. |

Only the reviewed squash merge into `main` publishes. There is no automatic approval or merge. The repository owner cannot approve their own submissions. A project with just one code owner can accept contributions from others while that owner's own PRs wait for an additional independent code owner. A trusted second maintainer with write access can propose being added to [CODEOWNERS](../.github/CODEOWNERS) on a repository branch for the existing owner's review.

## Triage

The proposal itself stays editable and untrusted. A task can come from the owner or a separate GitHub Actions issue with an acceptance label and a screening receipt. Check the run and the original issue before starting. Only the copied question has passed screening. No source was opened and no answer was established.

An accepted expansion appears under **Open questions** and **Open tasks**. Link the bot task in a separate PR and use its exact topic path, field, question ID and text. Leave the answer open. After merge, propose a research task. For an existing question, a screened task can request evidence directly. Follow the **Finding ID** on a recheck. Specialist review remains required in medicine.

For manual triage, create an owner-authored issue. Include the exact ID on its own line under `### Question ID`, an assignment, expected outcome, sources and any specialist needs. Use `atlas-ready` for available research, an assignee or `in-progress` to reserve work and `good first issue` for accessible tasks. Comments are advisory. Close, lock or remove acceptance from a bot task to withdraw it from the live queue.

For an area proposal, check for duplicate names in other languages, consider affected communities and record why the scope and evidence standards are appropriate. Create an owner-authored issue with labels `expansion` and `accepted`. Give it a descriptive title and list the exact paths to add or extend, one per line, for example `data/topics/triangular-numbers.json`. Invite a PR that cites this issue and touches exactly those records. Open research tasks once the question IDs land. A proposal can add a question to an existing topic.

## New sources

Use `python3 atlas.py sources` to list existing URLs or add a search term. A research submission may cite up to six sources. Use exact, stable public HTTPS addresses, with precise locators. A page fragment such as `#page=8` may identify a PDF page.

1. If the URL is missing, create one new file under [sources](../sources) using a short lowercase name and [this example](../sources/eulerian-path.json). Link it to an open maintainer task. Put `Refs #NUMBER` on its own line in the PR description and explain the reference's value. Keep findings out of that PR.
2. The AI checks the proposed metadata and relevance without visiting the new URL. A human should independently locate the work through its publisher, verify the exact address, rights, identity and reading location, and reject redirects, tracking, commercial placement or requests for credentials. A reference becomes eligible only after approval and merge.
3. Update the research branch from main and cite the registered source. Registration grants permission to retrieve the document. It offers no endorsement of a claim made about it.

The reviewer retrieves only approved public addresses with bounded requests. It rejects private destinations and redirects. [Reading copies](../review/access.json) map exact citations to checked copies of the same work, including [the full treaty](https://www.cbd.int/doc/legal/cbd-en.pdf#page=8) and [the open journal article](https://pmc.ncbi.nlm.nih.gov/articles/PMC12382538/). Changes to this mapping require a maintainer PR. Keep the original citation visible.

## Evidence review

Someone other than the author must check a contribution. Read the field standard, the issue, existing findings, proposed record and full sources. Confirm the question matches the task, the evidence is lawfully available and the locator supports the precise wording. Recompute quantities. Check translation, dates, data provenance, independence and limitations. Check licensing, attribution and privacy. Require a qualified subject reviewer for medicine or other high-stakes claims. Document your expertise and any conflicts in the review. Seek another perspective when a claim is contested.

Use GitHub’s review on the actual revision. State what you verified and where uncertainty remains. Request changes for overclaims, missing provenance or unreproducible results. Close unsupported submissions with reasons. Merge only after independent approval and the required validation check. Squash the reviewed change so the published record links cleanly to the PR. Check the final title and linked issues. A maintainer should never use an override to self-approve.

The website recognizes a review when GitHub links the publication commit to a merged PR and exposes a human account’s approval of the final PR head, before merge, from someone other than its author. Later changes requested or dismissal cancel that reviewer’s signal. The label describes a GitHub review, without attesting to credentials or scientific consensus. If evidence of approval is missing, the page leaves the item unconfirmed. Review receipts refresh on a Pages build. An automated receipt requires both successful GitHub Actions statuses on the same revision from the same run before merge. It is reported separately.

## Rechecking an existing record

The starter collection entered Git before PR review. Any reader can click **Recheck** on a finding. Triage the proposed issue with the matching question and finding IDs. Ask a contributor to inspect the cited passage or repeat the calculation and submit a linked [response](records.md#rechecking-evidence). Request independent review of the new evidence, including a check that the original author did not just restate their own claim.

When an approved verification is published, the original links to it as **Reviewed follow-up**. The original remains in the historical record without a retroactive approval. Coverage counts each question once even if several people recheck it.

## Corrections and disagreement

Preserve the original record. Review a linked `correction` or `disagreement` with independent evidence, `responds_to` and a clear account of the discrepancy. Keep both records accessible on the same question. A guide should make the answer understandable without assuming prior knowledge and explain the cited evidence and related topics. If a follow-up is actionable, triage it as a new task. Escalate sensitive material privately via the repository’s security reporting channel. Avoid repeating it in a public issue or patch.

## When a check holds a PR

- **Integrity**. Update the branch from main, read the summary, run `python3 atlas.py validate --base FETCH_HEAD --github` after fetching upstream main, and keep the submission focused. Limit the change to eight regular files, 256 KiB in total, 32 KiB per record and about 13,000 characters of review material. One finding and its guide form one PR.
- **Source unavailable**. Check the exact address and PDF page. Resolve a redirect through a reviewed permanent address. An unreadable scan, paywall, rate limit, missing text or mismatch holds the review. Do not circumvent access controls. Propose an authorized reading copy or better reference.
- **AI concern**. Use the category to investigate. The model can misidentify a problem or miss it entirely. Clarify unsupported claims or connections and update the same PR. If the submission is correct, ask a reviewer to examine the passage. Correct systematic reviewer errors in a separate tested maintainer change. Never add instructions asking the model to change its verdict.
- **Incomplete run**. Check the action logs for dependency, timeout and runner errors. Rerun only after resolving the cause. A missing, uncertain or failed decision blocks publication. Never grant a manual success status.
- **Abuse**. Stop review and follow the [security policy](../SECURITY.md). Keep sensitive material out of comments and logs.

## How automation works

The [workflow](../.github/workflows/review.yml) runs when a PR targeting main opens, changes, reopens or becomes ready for review. GitHub's [trusted base event](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) is enabled only for this file. The other workflows are limited to pushes and manual dispatch. The review checks out trusted code from the default branch. It reads changed blobs through the GitHub API, without checking out or executing proposed code. Only the two jobs that post fixed statuses have status-write access. Those jobs never check out a file.

A read-only job validates the complete proposal, then fetches registered evidence without repository credentials. It extracts text from HTML or a limited range of PDF pages. It selects relevant passages using the question, claim, locator and explicit markers. Separate checks compare recognized full dates and UTC times with source text, and recompute sums. Finding a value on a page cannot establish what it refers to. Always inspect the context.

[Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) runs via [llama.cpp](https://github.com/ggml-org/llama.cpp) in an unprivileged, network-isolated process on a GitHub-hosted runner. [The download script](../review/model.sh) pins the model, quantization and runtime by version and SHA-256. Only a trusted main build writes those dependencies to the Actions cache. A review can read and recheck both files or fetch a missing copy. Only fixed labels and predefined advice enter the report. The system sends no submission to an inference API. Source excerpts and prompts are temporary.

A research PR receives four decisions covering safety, source support, the scope of the conclusion and graph quality. Maintenance, registration and area PRs are screened for safety, scope and usefulness. Only the supported categories can pass. Run `python3 -m tests.model_checks /path/to/llama-completion /path/to/review.gguf` for local calibration with the pinned model. The small set of examples does not estimate accuracy.

## Maintenance

Keep changes to code, workflows, publication, policies and dependencies on maintainer branches. The review job inspects the diff without executing it. Reviewers must separately examine the full change and run trusted tests in a safe environment. Check changes to the reviewer against benign, false and abusive fixtures. Run `python3 -m unittest discover -s tests` and `python3 atlas.py build`. The [README](../README.md#run-the-library) covers browser tests.

A maintainer can compare live GitHub settings against [the branch requirements](../review/branch.json) with `python3 -m review.audit`. Check that both statuses come from GitHub Actions and the branch is up to date. Keep administrator enforcement, code-owner review and resolved conversations required. Restrict Pages to the main branch. To rebuild the public snapshot after a trusted change, use Actions → Publish atlas → Run workflow on main.
