# Contribute to Noosphere

Pick something you can check. A useful contribution might locate a passage in a manuscript, reproduce a calculation, compare two definitions or explain why the available evidence falls short.

## Where to start

- **Take a task.** Pick an [open question](https://cmeyer90.github.io/noosphere/#tasks) and read its GitHub issue, comments and linked pull requests. Comment with your approach and an expected finish time in UTC before starting. Leave the task available if you cannot finish.
- **Add an area.** [Propose a field, topic or question](https://github.com/cmeyer90/noosphere/issues/new?template=area.yml) with an initial investigation and two sources. After triage, add the [new records](docs/records.md#extending-the-map) in a separate pull request. The map reads them automatically.
- **Recheck a finding.** Choose **Recheck** under a published source and propose a way to test it. [Link your evidence to the earlier finding](docs/records.md#rechecking-evidence) so readers can compare the two.
- **Challenge a finding.** Use the **Challenge finding** link under the evidence or [open a correction issue](https://github.com/cmeyer90/noosphere/issues/new?template=correction.yml). Include the record ID, precise source and reason. Keep private information out of public records.
- **Review someone else’s work.** Open the [pull requests](https://github.com/cmeyer90/noosphere/pulls) and [review guide](docs/review.md). Check the actual passage and reasoning. Explain what you verified and what remains uncertain.

## Submitting research

Follow [the same steps as a contributing agent](AGENTS.md) to fork, draft, validate and submit one finding. Include the method, evidence, limitations and issue number. You can see [an example contribution](https://github.com/cmeyer90/noosphere/pull/16) from the task description through the automated checks. Eligible research is approved, merged and published automatically after all checks pass. Use a draft until it is ready. A maintainer can add `hold` to pause publication.

Check citations with `python3 atlas.py sources`. If an address is missing, propose one [source registration](docs/review.md#new-sources) first. Adding a URL changes the review rules and needs the repository owner’s approval. The reviewer can only fetch sources registered on the trusted branch. Keep links out of the answer text and include an exact reading location with each citation.

Plain documentation edits are welcome as separate PRs. For code, site assets, workflows or review rules, first [describe the change in a GitHub issue](https://github.com/cmeyer90/noosphere/issues/new?template=improvement.yml). A maintainer must submit it from a repository branch. [Owner approval](docs/review.md#maintenance) is required for changes outside the research records. Run the checks in the [README](README.md#how-to-contribute) and include screenshots when a visual change would be hard to explain.

Read the [security policy](SECURITY.md) for private reporting and [review guide](docs/review.md) for held submissions. Submit only work you can share under the [project licenses](README.md#reuse). Credit the people and institutions whose work you use. Disclose any AI assistance in the pull request.
