from datetime import date, datetime, timedelta

from sla import deadline_flag, sla_status

TODAY = date(2026, 12, 12)


def test_deadline_flags_relative():
    assert deadline_flag("2026-12-11", today=TODAY) == "overdue"
    assert deadline_flag("2026-12-12", today=TODAY) == "due_today"
    assert deadline_flag("2026-12-14", today=TODAY) == "due_soon"
    assert deadline_flag("2026-12-30", today=TODAY) == "on_track"
    assert deadline_flag(None, today=TODAY) == "no_date"
    assert deadline_flag("2026-12-01", status="Done", today=TODAY) == "completed"


def test_first_response_breach():
    old = (datetime(2026, 12, 12, 12) - timedelta(hours=10)).isoformat()
    s = sla_status({"priority": "Urgent", "created_at": old,
                    "status": "Open", "due_date": None,
                    "first_response_at": None},
                   now=datetime(2026, 12, 12, 12))
    assert s["first_response_breached"] is True
    assert s["flag"] == "no_date"
