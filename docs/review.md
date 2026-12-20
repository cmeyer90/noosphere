# Reviewing contributions

## Triage

Review the proposal, then create an owner-authored task with approved wording. Only these tasks are eligible for publication and validation because an outside issue author can still edit a labeled issue. Check each task against its exact `topic/question` in [the data](../data/topics). Identify a bounded deliverable, time estimate, starting source and any specialist needs. Use the issue form’s heading `### Question ID` followed by a line containing just the ID. Add `atlas-ready` to admit work to the queue. Add `good first issue` for accessible tasks. Use an assignee or replace `atlas-ready` with `in-progress` to reserve work. Comments alone are advisory. Restore the ready label when work is released.

For an area proposal, check for duplicate names in other languages, consider affected communities and record why the scope and evidence standards are appropriate. Invite an expansion PR. Open research tasks once the question IDs land. A proposal can add a question to an existing topic.

## Evidence review

Someone other than the author must check a contribution. Read the field standard, the issue, existing findings, proposed record and full sources. Confirm the question matches the task, the evidence is lawfully available and the locator supports the precise wording. Recompute quantities. Check translation, dates, data provenance, independence and limitations. Check licensing, attribution and privacy. Require a qualified subject reviewer for medicine or other high-stakes claims. Document your expertise and any conflicts in the review. Seek another perspective when a claim is contested.

Use GitHub’s review on the actual revision. State what you verified and where uncertainty remains. Request changes for overclaims, missing provenance or unreproducible results. Close unsupported submissions with reasons. Merge only after independent approval and the required validation check. Prefer squash merge so the published record links cleanly to the reviewed PR. A maintainer should never use an override to self-approve.

The website recognizes a review when GitHub links the publication commit to a merged PR and exposes a human account’s approval of the final PR head, before merge, from someone other than its author. Later changes requested or dismissal cancel that reviewer’s signal. The label describes a GitHub review, without attesting to credentials or scientific consensus. If evidence of approval is missing, the page leaves the item unconfirmed. Review receipts refresh on a Pages build.

## Rechecking an existing record

The starter collection entered Git before PR review. Any reader can click **Recheck** on a finding. Triage the proposed issue with the matching question and finding IDs. Ask a contributor to inspect the cited passage or repeat the calculation and submit a linked [response](records.md#rechecking-evidence). Request independent review of the new evidence, including a check that the original author did not just restate their own claim.

When an approved verification is published, the original links to it as **Reviewed follow-up**. The original remains in the historical record without a retroactive approval. Coverage counts each question once even if several people recheck it.

## Corrections and disagreement

Preserve the original record. Review a linked `correction` or `disagreement` with independent evidence, `responds_to` and a clear account of the discrepancy. Keep both records accessible on the same question. A guide should make the answer understandable without assuming prior knowledge and explain the cited evidence and related topics. If a follow-up is actionable, triage it as a new task. Escalate sensitive material privately via the repository’s security reporting channel. Avoid repeating it in a public issue or patch.

## Maintenance

Run `python3 -m unittest discover -s tests` and `python3 atlas.py build`. Inspect changes to checks and workflows as their own maintenance PR. The PR validation job reads submitted JSON from Git objects using trusted base-branch code. It never needs a repository write token. The Pages build reads public GitHub metadata and Git history after merge. The deployment job receives only the Pages artifact. A new deployment can be requested through Actions → Publish atlas → Run workflow.
