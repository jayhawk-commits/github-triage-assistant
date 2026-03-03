"""
Build triage report markdown from tagged items.
"""
from __future__ import annotations

from .rules import (
    ACTION_READY_MERGE,
    ACTION_SHARE_CI,
    ACTION_REVIEW_REQUESTED,
    ACTION_DRAFT_FOLLOW_UP,
    ACTION_STALE,
    ACTION_OTHER,
)


def build_report(items: list[dict], user: str) -> str:
    """Produce markdown report grouped by suggested action."""
    sections = [
        ("Ready to merge", ACTION_READY_MERGE),
        ("Share CI / CI pending", ACTION_SHARE_CI),
        ("Review requested", ACTION_REVIEW_REQUESTED),
        ("Draft PR – follow up", ACTION_DRAFT_FOLLOW_UP),
        ("Stale", ACTION_STALE),
        ("Other", ACTION_OTHER),
    ]
    lines = [
        "# Triage report",
        "",
        f"**User:** {user}",
        "",
        "---",
        "",
    ]
    for title, action_key in sections:
        group = [i for i in items if i.get("suggested_action") == action_key]
        if not group:
            continue
        lines.append(f"## {title}")
        lines.append("")
        for i in group:
            kind = "PR" if i.get("is_pr") else "Issue"
            url = i.get("url", "")
            repo = i.get("repo_full_name", "")
            num = i.get("number", "")
            title_text = (i.get("title") or "").replace("|", "\\|")
            detail = (i.get("action_detail") or "").replace("|", "\\|")
            ci = i.get("ci_status")
            ci_str = f" CI: {ci}" if ci else ""
            lines.append(f"- [{repo}#{num}]({url}) {kind}: {title_text}{ci_str}")
            if detail:
                lines.append(f"  - {detail}")
        lines.append("")

    if not any(i.get("suggested_action") == ak for i in items for _, ak in sections):
        lines.append("No items found.")
        lines.append("")

    return "\n".join(lines)
