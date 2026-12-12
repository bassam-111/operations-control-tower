# Operations Control Tower

A local-first MVP that merges four operations tools into one workflow:
**task triage → SLA/deadline flags → human-approved follow-up drafts →
audit log**, plus an honest **rules vs TF-IDF** classification comparison.

Built by Bassam Zafar (Operations Executive, BS Artificial Intelligence,
COMSATS University Islamabad) as a portfolio project for operations /
AI-automation roles. All sample data is fictional.

> **Safety by design:** follow-up drafts are **never auto-sent** (there is
> no send function in this codebase), internal notes can never appear in a
> draft or a CSV export, and ambiguous deadlines never invent a date.

## Stack (honest)

- **Flask 3.1.3** + **SQLite** (Python stdlib `sqlite3`, no ORM) —
  chosen because Flask was available/tested in the local environment;
  this is *not* FastAPI.
- **scikit-learn 1.9.1** for TF-IDF + LogisticRegression in the eval,
  with a pure-Python TF-IDF centroid fallback if sklearn is absent.
- No LLM, no API key, no external calls. Python 3.12.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py --seed        # fictional demo data, dates relative to today
# open http://127.0.0.1:5000
```

Tests and evaluation:

```bash
python -m pytest -q         # 22 tests
python eval.py              # rules vs TF-IDF on held-out split
```

## Features

- **Intake** (form + `POST /api/tasks`): client, title/description,
  owner, optional due date, priority hint, internal notes.
- **Rule-based triage** (`triage.py`): category (Billing, Technical
  Support, Client Request, Scheduling, Internal Ops), priority
  (Urgent/High/Normal/Low) and a confidence score, with:
  - *Whole-word matching* — "accounting summary" is Internal Ops, not a
    Client task via the substring "account".
  - *Negation handling* — "No rush, nothing urgent" is **Low**, not Urgent.
  - *Ambiguous deadlines* — "soon" / "next week" set
    `needs_clarification` and leave the due date empty. Only explicit
    dates (ISO `yyyy-mm-dd`, "today", "tomorrow") or a form-entered date
    are stored.
- **SLA / deadline flags** (`sla.py`): `overdue`, `due_today`,
  `due_soon` (≤2 days), `on_track`, `no_date`, `completed`, plus simple
  first-response / resolution targets per priority (e.g. Urgent: 4h / 24h).
- **Follow-up drafts** (`drafts.py`): generated for **human approval**
  only — approve / reject / edit (edit returns the draft to pending).
  The draft generator does not even accept `internal_notes` as an
  argument, so notes cannot leak into client-facing text.
- **Dashboard**: tasks sorted by priority/due date, counts by status,
  priority and SLA flag, status/priority filters.
- **Audit log**: every create, triage, draft generation, approval,
  rejection, edit, status change and CSV import is recorded.
- **CSV import/export**: import `client,title,description,owner,
  due_date,priority_hint,internal_notes`; export deliberately excludes
  internal notes.
- **Demo seed**: fictional clients, due dates generated relative to
  today at runtime, so the demo never renders as all-overdue.

## Sample input → output

```bash
curl -X POST http://127.0.0.1:5000/api/tasks -H 'Content-Type: application/json' -d '{
  "client": "Acme Dental (fictional)",
  "title": "Send revised invoice",
  "description": "Client was charged twice, no rush, nothing urgent",
  "owner": "Bassam"
}'
```

```json
{
  "category": "Billing",
  "priority": "Low",
  "confidence": 0.95,
  "due_date": null,
  "needs_clarification": 0,
  "status": "Open",
  "draft_status": "none",
  "sla": {"flag": "no_date", "first_response_target_hours": 48,
          "resolution_target_hours": 240}
}
```

(Excerpt — the API returns the full task record.)

## Rules vs TF-IDF: measured results

`data/labelled_messages.csv` holds **80 hand-written synthetic ops
messages** (16 per category, fictional). `eval.py` uses a stratified
held-out split (train 55 / test 25, seed 42). Measured locally:

| Approach | Accuracy | Macro-F1 |
|---|---|---|
| Rules (whole-word + negation) | **0.960** | **0.960** |
| TF-IDF + LogisticRegression | 0.640 | 0.620 |

The rules win here, and that is the honest lesson: with only 55 training
messages, a learned model cannot beat domain keywords a human already
knows. ML would need hundreds-to-thousands of real labelled tickets (and
cross-validation) before it earns its place — at which point it can catch
wording the rules miss. This is a comparison of approaches on synthetic
data, **not** a production accuracy claim.

## Architecture

```
app.py       Flask routes (dashboard, forms, JSON API, CSV), seed data
triage.py    Rule-based category/priority/confidence, deadline parsing
sla.py       Deadline flags + first-response/resolution targets
drafts.py    Follow-up draft text (no internal notes, no sending)
ml.py        TF-IDF + LogisticRegression (centroid fallback)
eval.py      Rules vs ML evaluation on held-out split
db.py        SQLite schema + audit log helpers
data/        80 labelled synthetic messages
tests/       22 pytest tests (triage, SLA, API, approval, CSV, ML)
templates/   Server-rendered dashboard / task / audit pages
```

## Screenshots

No screenshot is included yet (no fake images). To add real ones:
run `python app.py --seed`, open the dashboard, capture it, save as
`docs/dashboard.png`, and reference it here.

## Limitations

- Single-user local app: no authentication, no multi-tenancy.
- Rule keywords are English-only and hand-maintained; confidence is a
  heuristic score, not a calibrated probability.
- SLA targets are illustrative defaults, not any employer's real SLA.
- Synthetic eval data is small and templated; metrics will not transfer
  to real tickets.
- Drafts are template-based; a human still writes/edits the real message.

## Roadmap

1. Auth + roles (owner vs approver), Postgres for multi-user use.
2. Real labelled ticket set (sanitised) with cross-validation; promote
   ML only if it beats rules on held-out data.
3. Optional LLM draft *suggestions* behind the same human-approval gate,
   evaluated against templates before any claim is made.
4. Notifications (email/Slack) for overdue + due-today flags.
5. Per-client SLA targets and weekly ops summary export.

## License

MIT — see `LICENSE`.
