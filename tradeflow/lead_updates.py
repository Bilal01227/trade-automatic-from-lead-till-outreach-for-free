"""Validation and normalization for edits to a TradeFlow lead record."""
from __future__ import annotations

from datetime import date
from urllib.parse import urlparse
from typing import Any

from tradeflow.core import clean, score, site

EDITABLE_FIELDS = frozenset({
    "company", "contact", "email", "phone", "website", "country",
    "industry", "product", "source", "notes", "status", "next_followup", "optout",
})
TEXT_FIELDS = frozenset({
    "company", "contact", "email", "phone", "website", "country",
    "industry", "product", "source", "notes",
})
VALID_STATUSES = frozenset({
    "New", "Qualified", "Draft Ready", "Contacted", "Replied", "Customer", "Not a Fit",
})


def prepare_lead_updates(existing: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    """Return validated database updates and a score recalculated from the final record.

    The existing record is copied; caller-owned data is never mutated. The score is
    always computed server-side so a stale UI score cannot overwrite current data.
    """
    unknown = set(updates) - EDITABLE_FIELDS
    if unknown:
        raise ValueError(f"Unsupported lead fields: {', '.join(sorted(unknown))}")

    normalized = dict(updates)
    for field in TEXT_FIELDS.intersection(normalized):
        normalized[field] = clean(normalized[field])

    if "email" in normalized:
        normalized["email"] = normalized["email"].lower()

    if "website" in normalized:
        normalized["website"] = site(normalized["website"])
        normalized["domain"] = urlparse(normalized["website"]).hostname if normalized["website"] else ""

    if "status" in normalized and normalized["status"] not in VALID_STATUSES:
        raise ValueError("Unsupported lead status")

    if "next_followup" in normalized:
        value = normalized["next_followup"]
        if value:
            try:
                normalized["next_followup"] = date.fromisoformat(clean(value)).isoformat()
            except ValueError as exc:
                raise ValueError("Next follow-up must be an ISO date (YYYY-MM-DD)") from exc
        else:
            normalized["next_followup"] = ""

    if "optout" in normalized:
        try:
            optout = int(normalized["optout"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Opt-out must be 0 or 1") from exc
        if optout not in (0, 1):
            raise ValueError("Opt-out must be 0 or 1")
        normalized["optout"] = optout

    merged = dict(existing)
    merged.update(normalized)
    normalized["score"] = score(merged)
    return normalized
