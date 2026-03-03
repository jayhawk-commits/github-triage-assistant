#!/usr/bin/env python3
"""
Entrypoint: fetch items, enrich with CI, apply rules, write triage-report.md.
Reads GH_TOKEN and GH_USER from env; optional config.yaml for filters.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Add src to path for local runs
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.fetch import (
    fetch_assigned_and_review_requested,
    enrich_prs_with_draft,
    enrich_prs_ci,
)
from src.rules import apply_rules
from src.report import build_report


def load_config() -> dict:
    """Load optional config.yaml (repos, exclude_repos, days)."""
    import yaml
    config_path = Path(__file__).parent / "config.yaml"
    if not config_path.exists():
        return {}
    with open(config_path) as f:
        return yaml.safe_load(f) or {}


def main() -> int:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GH_TOKEN (or GITHUB_TOKEN) is required.", file=sys.stderr)
        return 1

    user = os.environ.get("GH_USER")
    if not user:
        print("GH_USER is required.", file=sys.stderr)
        return 1

    config = load_config()
    repos_filter = config.get("repos") or config.get("repos_filter")
    exclude_repos = config.get("exclude_repos") or []
    days = config.get("days")
    include_created = config.get("include_created_by", False)

    items = fetch_assigned_and_review_requested(
        token,
        user,
        include_created_by=include_created,
        repos_filter=repos_filter,
        exclude_repos=exclude_repos,
        days=days,
    )

    enrich_prs_with_draft(token, items)
    enrich_prs_ci(token, items)
    apply_rules(items, stale_days=config.get("stale_days", 14))

    report = build_report(items, user)
    out_path = Path(__file__).parent / "triage-report.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"Wrote {out_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
