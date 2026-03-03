"""
Phase 4: Optional LLM next steps. Gate with LLM_API_KEY.
When set, adds 1–3 suggested actions per item to the report.
"""
from __future__ import annotations


def suggest_next_steps(items: list[dict], api_key: str) -> None:
    """
    Call LLM for each item (or batch) and add llm_suggestion to each item.
    Mutates items in place. No-op if api_key is empty.
    """
    if not api_key or not api_key.strip():
        return
    # Stub: Phase 4 can be implemented with OpenAI/Anthropic/etc.
    # For each item, build context (title, body, last comments, CI status) and prompt.
    for i in items:
        i["llm_suggestion"] = ""
