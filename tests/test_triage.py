from datetime import date

from triage import triage

TODAY = date(2026, 12, 12)


def test_negated_urgency_is_not_urgent():
    r = triage("No rush, nothing urgent, send it when you can", today=TODAY)
    assert r.priority == "Low"


def test_not_urgent_phrase():
    assert triage("This is not urgent at all", today=TODAY).priority == "Low"


def test_real_urgency_still_urgent():
    r = triage("Urgent: the login page is down", today=TODAY)
    assert r.priority == "Urgent"
    assert r.category == "Technical Support"


def test_accounting_summary_not_client_via_substring():
    # "account" inside "accounting" must not trigger a Client category.
    r = triage("Prepare the accounting summary for internal review",
               today=TODAY)
    assert r.category == "Internal Ops"


def test_ambiguous_deadline_never_invents_date():
    for text in ["Client wants this soon", "Send the report next week",
                 "Please do it in a few days"]:
        r = triage(text, today=TODAY)
        assert r.suggested_due_date is None
        assert r.needs_clarification is True


def test_explicit_iso_date_is_used():
    r = triage("Send the invoice by 2026-12-20", today=TODAY)
    assert r.suggested_due_date == "2026-12-20"
    assert r.needs_clarification is False


def test_tomorrow_is_explicit_relative_date():
    r = triage("Schedule the meeting tomorrow", today=TODAY)
    assert r.suggested_due_date == "2026-12-13"


def test_billing_category_and_confidence():
    r = triage("Please send the invoice and confirm payment", today=TODAY)
    assert r.category == "Billing"
    assert 0.5 < r.confidence <= 0.95


def test_priority_hint_wins():
    r = triage("Send the invoice", priority_hint="High", today=TODAY)
    assert r.priority == "High"
