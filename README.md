# Operations Control Tower

[![CI](https://github.com/bassam-111/operations-control-tower/actions/workflows/ci.yml/badge.svg)](https://github.com/bassam-111/operations-control-tower/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Tests](https://img.shields.io/badge/tests-23%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/bassam-111/operations-control-tower)

A local-first operations workflow that combines **task intake → rule-based triage → SLA/deadline flags → human-approved follow-up drafts → audit logging**.

Built by Bassam Zafar (Operations Executive, BS Artificial Intelligence, COMSATS University Islamabad) as a portfolio project for operations and AI-automation roles. All sample data is fictional.

> **Safety by design:** follow-up drafts are never auto-sent. Internal notes cannot appear in drafts or CSV exports, and ambiguous deadlines do not invent a date.

## Portfolio case study

**Problem:** operations teams lose time reclassifying tasks, checking deadlines, drafting replies, and tracking who approved what.

**Build:** a transparent Flask + SQLite application that preserves a human approval step instead of silently using AI-generated content.

**Measured result:** on the 25-message held-out test split of 80 fictional, labelled operations messages (55 train / 25 test), a deliberately simple rules approach reached 96% accuracy and 96% macro-F1 versus 64% accuracy and 62% macro-F1 for TF-IDF + Logistic Regression.

**Key lesson:** on a small domain-specific dataset, encoded operations rules can outperform a learned model. The result is a reproducible comparison, not a claim of production accuracy.

## Stack

- Flask 3.1.3 and SQLite
- Python standard library for storage helpers
- scikit-learn for the TF-IDF comparison
- Pure-Python fallback if scikit-learn is unavailable
- pytest for automated tests

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py --seed
```

Open `http://127.0.0.1:5000`.

For Linux/macOS, activate the environment with `source .venv/bin/activate`.

## Live demo

**Try it:** https://operations-control-tower.onrender.com (read-only, fictional data; free hosting sleeps when idle, first load can take up to about a minute)

## Live demo mode

Setting `DEMO_MODE=1` runs a read-only demo with fictional seed data only:
browsing, filtering, audit log, and CSV export work, while intake, CSV
import, and the human-approval step for follow-up drafts are disabled
(write requests return 403). The demo database is SQLite on ephemeral
hosting, so it resets to the seed data on every restart, and a free/cheap
dyno sleeps when idle — the first request after a pause can take up to about a minute to wake. Run locally (above) for the full write workflow,
including approvals.

## Validation

```bash
python -m pytest -q
python eval.py
```

- 23 tests cover triage, SLA, API, approval, CSV, and ML paths.
- The evaluation uses a seeded 55/25 train-test split.
- See `data/labelled_messages.csv` and `eval.py` for the complete method.

## Features

- Task intake form and JSON API
- Category, priority, confidence, and deadline triage
- Whole-word matching and negation handling
- Overdue, due-today, due-soon, on-track, no-date, and completed flags
- Human-approved follow-up drafts
- Dashboard filtering and CSV import/export
- Complete audit logging
- Fictional demo seed data

## Architecture

```text
app.py       Flask routes, dashboard, JSON API, CSV, demo seed
triage.py    Category, priority, confidence, and deadline parsing
sla.py       Deadline and service-level flags
drafts.py    Human-approved follow-up text; no sending function
db.py        SQLite schema and audit-log helpers
eval.py      Rules versus TF-IDF evaluation
ml.py        TF-IDF and LogisticRegression comparison
tests/       Functional and unit tests
```

## Screenshots

Real dashboard screenshots should be added after running `python app.py --seed`. The repository intentionally does not include mock screenshots.

## Limitations

- Local single-user prototype; no authentication or multi-tenancy
- Rule keywords are English-only and maintained manually
- Confidence is heuristic rather than calibrated probability
- SLA targets are illustrative, not an employer SLA
- Synthetic evaluation data is small and templated
- Follow-up drafts require human review or editing
- The hosted demo is read-only (approvals disabled) and resets on restart (ephemeral SQLite)

## Roadmap

1. Authentication and role-based approval
2. PostgreSQL for multi-user use
3. Real, sanitised labelled tickets with cross-validation
4. Overdue and due-today notifications
5. Per-client SLA targets and weekly operations summaries

## License

MIT — see `LICENSE`.
