"""Follow-up draft generation for HUMAN approval.

Hard rules:
- Drafts are never auto-sent. There is no send function in this codebase.
- internal_notes must NEVER appear in a draft. This module does not
  accept internal_notes as an argument, so it cannot leak by accident.
"""
from __future__ import annotations


def generate_draft(*, client: str, title: str, category: str,
                   due_date: str | None = None,
                   needs_clarification: bool = False) -> str:
    lines = [
        f"Hi {client} team,",
        "",
        f"Following up on \"{title}\" ({category}). "
        "We are on it and will share the next update shortly.",
    ]
    if due_date:
        lines.append(f"Current target date: {due_date}.")
    elif needs_clarification:
        lines.append(
            "Could you confirm the date you need this by? "
            "We want to plan it properly rather than guess.")
    lines += ["", "Thanks for your patience.", "Operations team"]
    return "\n".join(lines)
