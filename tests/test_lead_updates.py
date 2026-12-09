from copy import deepcopy

import pytest

from tradeflow.lead_updates import prepare_lead_updates


BASE_LEAD = {
    "company": "Acme Trading",
    "contact": "Alex Morgan",
    "email": "sales@acme.example",
    "phone": "+1 555 0100",
    "website": "https://acme.example",
    "domain": "acme.example",
    "country": "United States",
    "industry": "Industrial equipment",
    "product": "Pumps",
    "source": "Import",
    "notes": "",
    "status": "New",
    "next_followup": "",
    "optout": 0,
    "score": 100,
}


def test_email_and_website_edits_are_normalized_and_score_is_recomputed():
    updates = prepare_lead_updates(
        BASE_LEAD,
        {"email": "  SALES@ACME.EXAMPLE ", "website": "www.acme.example"},
    )
    assert updates["email"] == "sales@acme.example"
    assert updates["website"] == "https://www.acme.example"
    assert updates["domain"] == "www.acme.example"
    assert updates["score"] == 100


def test_invalid_email_reduces_score_even_when_client_sends_stale_score():
    updates = prepare_lead_updates(BASE_LEAD, {"email": "not-an-email"})
    assert updates["email"] == "not-an-email"
    assert updates["score"] < BASE_LEAD["score"]


def test_status_only_update_preserves_current_score():
    updates = prepare_lead_updates(BASE_LEAD, {"status": "Qualified"})
    assert updates["status"] == "Qualified"
    assert updates["score"] == BASE_LEAD["score"]


def test_update_does_not_mutate_existing_record():
    original = deepcopy(BASE_LEAD)
    prepare_lead_updates(BASE_LEAD, {"company": "New Company"})
    assert BASE_LEAD == original


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"unknown": "value"}, "Unsupported lead fields"),
        ({"status": "Random Stage"}, "Unsupported lead status"),
        ({"next_followup": "not-a-date"}, "ISO date"),
        ({"optout": 2}, "Opt-out must be 0 or 1"),
    ],
)
def test_invalid_updates_are_rejected(updates, message):
    with pytest.raises(ValueError, match=message):
        prepare_lead_updates(BASE_LEAD, updates)
