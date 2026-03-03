"""
Phase 1: Fetch issues/PRs assigned to or review-requested of a user.
Uses GitHub API with an installation token (GitHub App).
"""
from __future__ import annotations

from github import Github
from github.Issue import Issue
from github.PullRequest import PullRequest


def _normalize_issue(issue: Issue, reason: str) -> dict:
    """Turn a PyGithub Issue into a flat dict for rules/report."""
    is_pr = issue.pull_request is not None
    assignees = [a.login for a in (issue.assignees or [])]
    # For PRs, get requested reviewers if available
    reviewers: list[str] = []
    if is_pr and hasattr(issue, "get_review_requests"):
        try:
            req = issue.get_review_requests()
            if req and hasattr(req[0], "get_users"):
                reviewers = [u.login for u in req[0].get_users()]
            elif req:
                reviewers = [u.login for u in req]
        except Exception:
            pass
    return {
        "repo_full_name": issue.repository.full_name,
        "number": issue.number,
        "title": issue.title,
        "state": issue.state,
        "url": issue.html_url,
        "author": issue.user.login if issue.user else "",
        "assignees": assignees,
        "reviewers": reviewers,
        "labels": [lb.name for lb in (issue.labels or [])],
        "is_pr": is_pr,
        "draft": getattr(issue, "draft", False) if is_pr else False,
        "body": (issue.body or "")[:500],
        "updated_at": issue.updated_at,
        "reason": reason,
    }


def fetch_assigned_and_review_requested(
    token: str,
    user: str,
    *,
    state: str = "open",
    include_created_by: bool = False,
    repos_filter: list[str] | None = None,
    exclude_repos: list[str] | None = None,
    days: int | None = None,
) -> list[dict]:
    """
    Fetch issues/PRs assigned to `user` and PRs where `user` is requested reviewer.
    Optionally filter by repos and updated_in last N days.
    Returns list of normalized item dicts (deduplicated by repo+number).
    """
    from datetime import datetime, timezone, timedelta

    g = Github(token)
    seen: set[tuple[str, int]] = set()
    items: list[dict] = []
    cutoff = None
    if days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    def _repo_allowed(full_name: str) -> bool:
        if exclude_repos and full_name in exclude_repos:
            return False
        if repos_filter is not None and len(repos_filter) > 0 and full_name not in repos_filter:
            return False
        return True

    def _add(issue: Issue, reason: str) -> None:
        key = (issue.repository.full_name, issue.number)
        if key in seen:
            return
        if not _repo_allowed(issue.repository.full_name):
            return
        if cutoff and (issue.updated_at is None or issue.updated_at.replace(tzinfo=timezone.utc) < cutoff):
            return
        seen.add(key)
        items.append(_normalize_issue(issue, reason))

    # Search: assigned to user
    try:
        for issue in g.search_issues(f"assignee:{user} is:{state}", sort="updated", order="desc"):
            _add(issue, "assigned")
    except Exception:
        pass  # Search can rate-limit; continue without assignee results

    # Search: review requested from user (PRs only in practice)
    try:
        for issue in g.search_issues(f"review-requested:{user} is:{state}", sort="updated", order="desc"):
            _add(issue, "review_requested")
    except Exception as e:
        pass  # already may have error row from assignee

    # Optional: created by user
    if include_created_by:
        try:
            for issue in g.search_issues(f"author:{user} is:{state}", sort="updated", order="desc"):
                _add(issue, "created")
        except Exception:
            pass

    # Merge reason if we see same issue from both assignee and review-requested
    by_key: dict[tuple[str, int], dict] = {}
    for i in items:
        key = (i["repo_full_name"], i["number"])
        if key in by_key:
            by_key[key]["reason"] = "assigned, review_requested"
        else:
            by_key[key] = i
    items = list(by_key.values())

    # Sort by updated_at descending
    items.sort(key=lambda x: (x["updated_at"] or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)

    return items


def enrich_prs_with_draft(token: str, items: list[dict]) -> None:
    """Set draft=True/False for each PR by fetching the PR. Mutates items in place."""
    g = Github(token)
    for i in items:
        if not i.get("is_pr"):
            continue
        try:
            repo = g.get_repo(i["repo_full_name"])
            pr = repo.get_pull(i["number"])
            i["draft"] = pr.draft
        except Exception:
            i["draft"] = False


def enrich_prs_ci(token: str, items: list[dict]) -> None:
    """
    For each PR, set ci_status: 'green' | 'red' | 'pending' and optionally ci_url (first check run URL).
    Mutates items in place.
    """
    g = Github(token)
    for i in items:
        if not i.get("is_pr"):
            i["ci_status"] = None
            i["ci_url"] = None
            continue
        i["ci_status"] = None
        i["ci_url"] = None
        try:
            repo = g.get_repo(i["repo_full_name"])
            pr = repo.get_pull(i["number"])
            head_sha = pr.head.sha
            commit = repo.get_commit(head_sha)
            runs = list(commit.get_check_runs())
            if not runs:
                i["ci_status"] = "pending"
                continue
            conclusions = [r.conclusion for r in runs if r.conclusion]
            if any(c == "failure" for c in conclusions):
                i["ci_status"] = "red"
            elif any(c == "cancelled" for c in conclusions) and not any(c == "success" for c in conclusions):
                i["ci_status"] = "red"
            elif all(c == "success" for c in conclusions) and len(conclusions) == len(runs):
                i["ci_status"] = "green"
            else:
                i["ci_status"] = "pending"
            if runs and hasattr(runs[0], "html_url") and runs[0].html_url:
                i["ci_url"] = runs[0].html_url
            else:
                i["ci_url"] = commit.html_url if commit.html_url else None
        except Exception:
            i["ci_status"] = "pending"
            i["ci_url"] = None
