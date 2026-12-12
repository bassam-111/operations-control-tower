"""Rule-based triage: whole-word matching + negation handling.

Lessons baked in:
- "No rush, nothing urgent" must NOT be Urgent (negated urgency).
- "accounting summary" must NOT be a Client task via the substring
  "account" inside "accounting" (whole-word matching only).
- Ambiguous deadlines ("soon", "next week") never invent a date:
  due_date stays None and needs_clarification is set.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

CATEGORIES = ["Billing", "Technical Support", "Client Request",
              "Scheduling", "Internal Ops"]

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Billing": ["invoice", "invoices", "billing", "payment", "payments",
                "refund", "charge", "charged", "receipt", "quotation",
                "quote", "price", "pricing", "budget", "cost", "paid",
                "overdue payment", "purchase order"],
    "Technical Support": ["error", "bug", "broken", "login", "password",
                          "crash", "crashed", "outage", "down", "not working",
                          "access", "permission", "website", "app", "sync",
                          "upload", "download", "server", "database"],
    "Client Request": ["client", "customer", "account manager", "onboarding",
                       "proposal", "deliverable", "campaign", "design",
                       "content", "report for", "presentation", "feedback",
                       "revision", "approval from client"],
    "Scheduling": ["meeting", "schedule", "reschedule", "calendar", "call",
                   "appointment", "deadline", "reminder", "follow up",
                   "follow-up", "book", "booking", "slot", "agenda"],
    "Internal Ops": ["internal", "team", "process", "checklist", "sop",
                     "documentation", "training", "hiring", "standup",
                     "rota", "shift", "inventory", "vendor", "office",
                     "accounting summary", "summary"],
}

URGENT_WORDS = ["urgent", "urgently", "asap", "critical", "immediately",
                "emergency", "blocked", "outage", "escalate", "escalation"]
HIGH_WORDS = ["important", "priority", "overdue", "today", "escalated",
              "waiting on us", "chasing"]
LOW_PHRASES = ["no rush", "no hurry", "whenever", "when you can",
               "low priority", "not urgent", "nothing urgent",
               "not critical", "non-urgent", "non urgent", "at your convenience"]

NEGATORS = {"no", "not", "never", "nothing", "isn't", "isnt", "don't", "dont"}
AMBIGUOUS_DEADLINES = ["soon", "next week", "later", "sometime",
                       "in a few days", "end of the week", "end of week",
                       "when possible", "as soon as possible", "shortly",
                       "in due course", "next month"]


def _whole_word_hits(text: str, phrases: list[str]) -> list[str]:
    """Return phrases present as whole words/phrases (not substrings)."""
    hits = []
    for phrase in phrases:
        pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
        if re.search(pattern, text):
            hits.append(phrase)
    return hits


def _is_negated(text: str, phrase: str) -> bool:
    """True if every occurrence of phrase is preceded (<=3 words) by a negator."""
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    occurrences = list(re.finditer(pattern, text))
    if not occurrences:
        return False
    for m in occurrences:
        before = text[:m.start()].strip().split()[-3:]
        before = [w.strip(",.;:!?") for w in before]
        if not any(w in NEGATORS for w in before):
            return False  # at least one un-negated occurrence
    return True


@dataclass
class TriageResult:
    category: str
    priority: str  # Urgent | High | Normal | Low
    confidence: float
    needs_clarification: bool = False
    suggested_due_date: str | None = None  # ISO date, only if explicit
    reasons: list[str] = field(default_factory=list)


def parse_explicit_date(text: str, today: date | None = None) -> str | None:
    """Only unambiguous dates: ISO yyyy-mm-dd, 'today', 'tomorrow'."""
    today = today or date.today()
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    lowered = text.lower()
    if re.search(r"(?<!\w)tomorrow(?!\w)", lowered):
        return (today + timedelta(days=1)).isoformat()
    if re.search(r"(?<!\w)today(?!\w)", lowered):
        return today.isoformat()
    return None


def triage(text: str, priority_hint: str | None = None,
           today: date | None = None) -> TriageResult:
    lowered = (text or "").lower()
    reasons: list[str] = []

    # --- category (whole-word, negation-aware) ---
    scores: dict[str, int] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = [h for h in _whole_word_hits(lowered, keywords)
                if not _is_negated(lowered, h)]
        if hits:
            scores[category] = len(hits)
            reasons.append(f"{category}: matched {', '.join(sorted(hits))}")
    if scores:
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        category, top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0
        confidence = round(min(0.95, 0.55 + 0.15 * top + 0.1 * (top - second)), 2)
    else:
        category, confidence = "Internal Ops", 0.30
        reasons.append("No category keyword matched; defaulted to Internal Ops")

    # --- priority (negation-aware) ---
    low_hits = _whole_word_hits(lowered, LOW_PHRASES)
    urgent_hits = [h for h in _whole_word_hits(lowered, URGENT_WORDS)
                   if not _is_negated(lowered, h)]
    high_hits = [h for h in _whole_word_hits(lowered, HIGH_WORDS)
                 if not _is_negated(lowered, h)]
    if low_hits and not urgent_hits:
        priority = "Low"
        reasons.append(f"Low: matched {', '.join(low_hits)}")
    elif urgent_hits:
        priority = "Urgent"
        reasons.append(f"Urgent: matched {', '.join(urgent_hits)}")
    elif high_hits:
        priority = "High"
        reasons.append(f"High: matched {', '.join(high_hits)}")
    else:
        priority = "Normal"
    # A human hint wins over rules, but is recorded as a hint.
    if priority_hint and priority_hint.strip().title() in (
            "Urgent", "High", "Normal", "Low"):
        priority = priority_hint.strip().title()
        reasons.append(f"Priority set from human hint: {priority}")

    # --- deadline: never invent one ---
    explicit = parse_explicit_date(lowered, today=today)
    ambiguous = _whole_word_hits(lowered, AMBIGUOUS_DEADLINES)
    needs_clarification = bool(ambiguous) and explicit is None
    if needs_clarification:
        reasons.append(
            f"Ambiguous deadline ({', '.join(ambiguous)}): no date invented, "
            "clarification needed")

    return TriageResult(category=category, priority=priority,
                        confidence=confidence,
                        needs_clarification=needs_clarification,
                        suggested_due_date=explicit, reasons=reasons)


def predict_category(text: str) -> str:
    """Category-only prediction, used by eval.py against the ML model."""
    return triage(text).category
