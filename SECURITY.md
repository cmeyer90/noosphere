# Security and abuse reporting

[Report a vulnerability privately](https://github.com/cmeyer90/noosphere/security/advisories/new) if you find a way to tamper with the reviewer, publish without approval, expose credentials or compromise visitors. Include the affected file or URL, revision, impact and minimal safe steps to confirm the problem. Keep secrets, private records and harmful material out of reports and test fixtures. GitHub describes the [private reporting process](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).

For harmful or potentially illegal material and spam, use [GitHub’s reporting tools](https://docs.github.com/en/communities/maintaining-your-safety-on-github/reporting-abuse-or-spam). Refer to a URL or record ID. Do not download, copy or repost the material. A disagreement over an ordinary scientific or historical claim belongs in an [evidence challenge](https://github.com/cmeyer90/noosphere/issues/new?template=correction.yml).

## What the protections cover

Noosphere publishes from `main` only. GitHub hosts the site, pull requests and the review process. Anyone can submit an issue or PR, and those submissions can be visible on GitHub immediately. Passing every check can result in automatic approval and publication of structured research. A review cannot certify accuracy, legality, licensing or safety.

- Outside research is limited to structured records. Sensitive changes require a separate maintainer branch. The page excludes editable outside submissions and marks contributed source links with `nofollow ugc`.
- The [review workflow](.github/workflows/review.yml) reads file data through GitHub using trusted code. A separate offline process inspects the evidence. The model has no credentials or network access. It can only return a fixed category.
- Separate jobs can approve and squash-merge only the exact research revision that passed review. The [owner rules](.github/CODEOWNERS) protect every other file, including the source registry, site and workflow definitions. The reviewer cannot waive the owner requirement.
- The checks and [approval rules](review/branch.json) apply to administrators as well. Administrators can still change repository settings. Protect the owner account with [strong authentication](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa) and keep write access limited. Check the [maintainer guide](docs/review.md) before granting access.
- To check for configuration changes, run `python3 -m review.audit` from a trusted checkout with an administrator’s authenticated GitHub CLI. It only reads settings. Recheck collaborators, installed apps, deploy keys, webhooks and security alerts in GitHub too.

## Maintainer response

1. Apply `hold` to the PR, cancel any active run and dismiss its approval if already present. Close the PR if necessary. For a broader incident, disable the review workflow and prevent further merges while assessing the impact. Hide or restrict abusive discussion. Unpublish Pages if harmful material is live. Record identifiers, timestamps and affected revisions privately without reproducing the material.
2. Revoke unauthorized access and address any [exposed credentials](https://docs.github.com/en/code-security/tutorials/remediate-leaked-secrets/remediating-a-leaked-secret). Examine the relevant Actions runs, changes to settings and deployments. Clear suspect caches before any rebuild.
3. Compare against the last trusted revision. Restore safe code through an independently reviewed PR. Preserve ordinary scholarly corrections as linked findings. For confidential or unlawful material, containment and removal take priority over retaining history. Follow [GitHub’s sensitive data guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) and contact GitHub Support where needed.
4. Verify rules, source addresses and dependencies. Run the tests and the settings audit, rebuild from trusted `main` and inspect the live page and JSON exports. Document the cause and add a regression test without exposing the original sensitive content.
