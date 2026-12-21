"""Read back effective GitHub repository settings. No writes, no secret values."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

from tools.github import OWNER, REPO


def get(path):
    result = subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "GET",
            "-H",
            "X-GitHub-Api-Version: 2026-03-10",
            f"repos/{REPO}{path}",
        ],
        capture_output=True,
        timeout=30,
        check=True,
    )
    if path == "/vulnerability-alerts":
        return result.returncode == 0 and not result.stdout.strip()
    return json.loads(result.stdout)


def protections(actual):
    required = json.loads((Path(__file__).parent / "branch.json").read_text(encoding="utf-8"))
    for name in (
        "enforce_admins",
        "required_conversation_resolution",
        "required_linear_history",
        "allow_force_pushes",
        "allow_deletions",
    ):
        yield name, actual.get(name, {}).get("enabled") is required[name]
    review = actual.get("required_pull_request_reviews", {})
    for name, minimum in required["required_pull_request_reviews"].items():
        if name == "required_approving_review_count":
            yield name, review.get(name, 0) == minimum
        else:
            yield name, review.get(name) is minimum
    yield (
        "No PR bypasses",
        not any(
            review.get("bypass_pull_request_allowances", {}).get(k)
            for k in ("users", "teams", "apps")
        ),
    )
    checks = actual.get("required_status_checks", {})
    yield "Current base required", checks.get("strict") is True
    expected = required["required_status_checks"]["checks"]
    for item in expected:
        yield item["context"] + " from GitHub Actions", item in checks.get("checks", [])


def owner_rules(content):
    rules = [
        line.split()
        for line in content.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return rules == [
        ["*", "@" + OWNER],
        ["/data/findings/*.json"],
        ["/data/guides/*.json"],
        ["/data/topics/*.json"],
        ["/data/fields/*.json"],
        ["/sources/*.json"],
    ]


def trusted_events(rules):
    """Match the complete set of active repository event restrictions."""
    review = [".github/workflows/review.yml"]
    proposals = [".github/workflows/proposals.yml"]
    return (
        len(rules) == 3
        and (review, [], {"pull_request_target", "workflow_dispatch"}) in rules
        and (proposals, [], {"issues", "workflow_dispatch"}) in rules
        and any(
            paths == ["~ALL"]
            and sorted(except_for or []) == sorted(review + proposals)
            and events == {"push", "workflow_dispatch"}
            for paths, except_for, events in rules
        )
    )


def controls(read=get):
    yield from protections(read("/branches/main/protection"))
    yield "CODEOWNERS syntax", read("/codeowners/errors").get("errors") == []
    owners = read("/contents/.github/CODEOWNERS?ref=main")
    yield (
        "Owner required outside structured research",
        owners["encoding"] == "base64"
        and owner_rules(base64.b64decode(owners["content"]).decode("utf-8")),
    )
    repo = read("")
    yield (
        "Squash-only merges",
        repo["allow_squash_merge"]
        and not any(
            repo[key] for key in ["allow_merge_commit", "allow_rebase_merge", "allow_auto_merge"]
        ),
    )
    yield (
        "Protected publication path",
        repo["default_branch"] == "main" and repo["has_pages"] and not repo["has_wiki"],
    )
    yield (
        "PR title and no unreviewed commit messages",
        repo["squash_merge_commit_title"] == "PR_TITLE"
        and repo["squash_merge_commit_message"] == "BLANK",
    )
    for setting in ("secret_scanning", "secret_scanning_push_protection"):
        yield (
            setting,
            repo.get("security_and_analysis", {}).get(setting, {}).get("status") == "enabled",
        )
    yield "Dependency vulnerability alerts", read("/vulnerability-alerts")
    yield (
        "Private security reports",
        read("/private-vulnerability-reporting").get("enabled") is True,
    )
    actions = read("/actions/permissions")
    yield (
        "Pinned Actions",
        actions["enabled"]
        and actions["sha_pinning_required"]
        and actions["allowed_actions"] == "selected",
    )
    allowed = read("/actions/permissions/selected-actions")
    yield (
        "GitHub-owned Actions only",
        allowed["github_owned_allowed"]
        and not allowed["verified_allowed"]
        and not allowed["patterns_allowed"],
    )
    token = read("/actions/permissions/workflow")
    yield (
        "Read by default, explicit review jobs may approve",
        token["default_workflow_permissions"] == "read"
        and token["can_approve_pull_request_reviews"] is True,
    )
    yield (
        "External fork run policy",
        read("/actions/permissions/fork-pr-contributor-approval")["approval_policy"]
        == "all_external_contributors",
    )
    policies = read("/actions/policies")["policies"]
    enabled = []
    for row in policies:
        if row["enforcement"] != "active" or row["source_type"] != "Repository":
            continue
        rule = read(f"/actions/policies/{int(row['id'])}")
        paths = rule["conditions"].get("workflow_path", {})
        for item in rule["rules"]:
            if item["type"] == "restrict_action_events":
                enabled.append(
                    (
                        paths.get("include"),
                        paths.get("exclude"),
                        set(item["parameters"]["allowed_events"]),
                    )
                )
    yield "PR and issue events restricted to their named workflows", trusted_events(enabled)
    pages = read("/pages")
    yield "HTTPS Pages from Actions", pages["https_enforced"] and pages["build_type"] == "workflow"
    rules = read("/environments/github-pages/deployment-branch-policies")
    yield (
        "Only main can publish",
        rules["total_count"] == 1
        and [(p["type"], p["name"]) for p in rules["branch_policies"]] == [("branch", "main")],
    )


def main():
    failed = 0
    try:
        for label, ok in controls():
            print("OK" if ok else "CHECK", label)
            failed += not ok
    except (KeyError, ValueError, subprocess.SubprocessError, OSError):
        print("Unable to read all settings. Run with the GitHub CLI and repository admin access.")
        return 2
    if failed:
        print(f"{failed} settings need attention.")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
