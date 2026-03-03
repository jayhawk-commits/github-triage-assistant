"""
Phase 3: Rule-based low-hanging fruit suggestions.
Tags each item with suggested_action and optional detail.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta


# Action keys for grouping in the report
ACTION_READY_MERGE = "ready_to_merge"
ACTION_SHARE_CI = "share_ci"
ACTION_REVIEW_REQUESTED = "review_requested"
ACTION_DRAFT_FOLLOW_UP = "draft_follow_up"
ACTION_STALE = "stale"
ACTION_OTHER = "other"


def _days_ago(dt: datetime | None) -> int | None:
    if dt is None:
        return None
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    return delta.days


def apply_rules(items: list[dict], *, stale_days: int = 14) -> list[dict]:
    """
    Add suggested_action and action_detail to each item. Mutates items in place.
    """
    for i in items:
        i["suggested_action"] = ACTION_OTHER
        i["action_detail"] = ""

        if i.get("is_pr"):
            ci = i.get("ci_status")
            draft = i.get("draft", False)
            days = _days_ago(i.get("updated_at"))

            if draft and days is not None and days >= stale_days:
                i["suggested_action"] = ACTION_DRAFT_FOLLOW_UP
                i["action_detail"] = f"Draft PR, no activity for {days} days. Consider marking ready or closing."
            elif ci == "green" and not draft:
                i["suggested_action"] = ACTION_READY_MERGE
                i["action_detail"] = "CI green. Consider merging if review is done."
            elif ci in ("red", "pending") and i.get("ci_url"):
                i["suggested_action"] = ACTION_SHARE_CI
                i["action_detail"] = "Post CI link in PR comment." if ci == "red" else "CI pending. Share run link if needed."
            elif "review_requested" in i.get("reason", ""):
                i["suggested_action"] = ACTION_REVIEW_REQUESTED
                i["action_detail"] = "Your review requested."
            else:
                i["suggested_action"] = ACTION_OTHER
                i["action_detail"] = "Open PR."
        else:
            # Issue
            days = _days_ago(i.get("updated_at"))
            if days is not None and days >= stale_days:
                i["suggested_action"] = ACTION_STALE
                i["action_detail"] = f"No activity for {days} days."
            else:
                i["suggested_action"] = ACTION_OTHER
                i["action_detail"] = "Open issue."

    return items
