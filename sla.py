"""SLA / deadline flags. All dates relative to an injectable 'today'
so tests and demo data never go stale."""
from __future__ import annotations

from datetime import date, datetime

# (first-response hours, resolution hours) per priority — simple,
# documented targets, not a claim about any real employer's SLA.
SLA_TARGETS = {
    "Urgent": (4, 24),
    "High": (8, 48),
    "Normal": (24, 120),
    "Low": (48, 240),
}
DUE_SOON_DAYS = 2


def deadline_flag(due_date: str | None, status: str = "Open",
                  today: date | None = None) -> str:
    """overdue | due_today | due_soon | on_track | no_date | completed"""
    if status == "Done":
        return "completed"
    if not due_date:
        return "no_date"
    today = today or date.today()
    due = date.fromisoformat(due_date)
    delta = (due - today).days
    if delta < 0:
        return "overdue"
    if delta == 0:
        return "due_today"
    if delta <= DUE_SOON_DAYS:
        return "due_soon"
    return "on_track"


def sla_status(task: dict, now: datetime | None = None) -> dict:
    """First-response / resolution style check based on task age."""
    now = now or datetime.now()
    priority = task.get("priority") or "Normal"
    response_h, resolution_h = SLA_TARGETS.get(priority, SLA_TARGETS["Normal"])
    created_raw = task.get("created_at")
    age_hours = None
    if created_raw:
        created = datetime.fromisoformat(created_raw)
        age_hours = round((now - created).total_seconds() / 3600, 1)
    responded = bool(task.get("first_response_at"))
    done = task.get("status") == "Done"
    return {
        "flag": deadline_flag(task.get("due_date"), task.get("status", "Open"),
                              today=now.date()),
        "age_hours": age_hours,
        "first_response_target_hours": response_h,
        "resolution_target_hours": resolution_h,
        "first_response_breached": bool(
            age_hours is not None and not responded and not done
            and age_hours > response_h),
        "resolution_breached": bool(
            age_hours is not None and not done and age_hours > resolution_h),
    }
