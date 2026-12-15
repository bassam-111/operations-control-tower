"""Operations Control Tower — local MVP.

Flask + SQLite (stdlib). No auto-send anywhere: follow-up drafts only
move through pending -> approved / rejected / edited by a human.
Run:  python app.py            (http://127.0.0.1:5000)
Seed: python app.py --seed     (fictional demo data, relative dates)
"""
from __future__ import annotations

import csv
import io
import os
import sys
from collections import Counter
from datetime import date, timedelta

from flask import (Flask, abort, jsonify, redirect, render_template,
                   request, url_for, Response)

import db
from drafts import generate_draft
from sla import sla_status
from triage import triage

EXPORT_COLUMNS = ["id", "client", "title", "description", "owner",
                  "due_date", "category", "priority", "confidence",
                  "needs_clarification", "status", "draft_status",
                  "created_at"]  # internal_notes deliberately excluded


def create_task(conn, *, client, title, description="", owner="",
                due_date=None, priority_hint="", internal_notes=""):
    text = f"{title}. {description}"
    result = triage(text, priority_hint=priority_hint or None)
    # Explicit form date wins; else only an explicit date in text;
    # ambiguous wording leaves due_date None (never invented).
    final_due = due_date or result.suggested_due_date
    task_id = db.insert_task(conn, {
        "client": client, "title": title, "description": description,
        "owner": owner, "due_date": final_due,
        "priority_hint": priority_hint, "internal_notes": internal_notes,
        "category": result.category, "priority": result.priority,
        "confidence": result.confidence,
        "needs_clarification": int(result.needs_clarification and not final_due),
        "status": "Open", "draft_status": "none",
    })
    db.audit(conn, task_id, "create", f"client={client}")
    db.audit(conn, task_id, "triage",
             f"{result.category}/{result.priority} "
             f"conf={result.confidence}; {'; '.join(result.reasons)}")
    conn.commit()
    return db.get_task(conn, task_id)


def make_draft(conn, task):
    # internal_notes is NOT passed to generate_draft — by design.
    text = generate_draft(client=task["client"], title=task["title"],
                          category=task["category"],
                          due_date=task["due_date"],
                          needs_clarification=bool(task["needs_clarification"]))
    db.update_task(conn, task["id"],
                   {"draft_text": text, "draft_status": "pending"})
    db.audit(conn, task["id"], "draft_generated", "awaiting human approval")
    conn.commit()
    return db.get_task(conn, task["id"])


def import_csv_text(conn, text: str) -> int:
    reader = csv.DictReader(io.StringIO(text))
    count = 0
    for row in reader:
        if not (row.get("client") and row.get("title")):
            continue
        create_task(conn, client=row["client"].strip(),
                    title=row["title"].strip(),
                    description=(row.get("description") or "").strip(),
                    owner=(row.get("owner") or "").strip(),
                    due_date=(row.get("due_date") or "").strip() or None,
                    priority_hint=(row.get("priority_hint") or "").strip(),
                    internal_notes=(row.get("internal_notes") or "").strip())
        count += 1
    db.audit(conn, None, "csv_import", f"{count} tasks imported")
    conn.commit()
    return count


def export_csv_text(conn) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=EXPORT_COLUMNS,
                            extrasaction="ignore")
    writer.writeheader()
    for task in db.list_tasks(conn):
        writer.writerow(task)
    return out.getvalue()


def seed_demo(conn) -> int:
    """Fictional clients only; dates relative to today so the demo
    never renders as all-overdue."""
    today = date.today()
    samples = [
        ("Acme Dental (fictional)", "Send revised invoice for March",
         "Client says they were charged twice, please check billing.",
         "Bassam", today - timedelta(days=2), ""),
        ("BluePeak Logistics (fictional)", "Login page error for dispatch team",
         "Urgent: users cannot login, error on the portal.", "Bassam",
         today, ""),
        ("Northwind Retail (fictional)", "Campaign proposal revision",
         "Client feedback received, revision needed soon.", "Sara",
         None, ""),
        ("Acme Dental (fictional)", "Monthly report for the client",
         "Prepare the monthly report, no rush, nothing urgent.", "Bassam",
         today + timedelta(days=5), ""),
        ("Internal", "Accounting summary for internal review",
         "Prepare the accounting summary and update the checklist.",
         "Bassam", today + timedelta(days=1), ""),
        ("BluePeak Logistics (fictional)", "Schedule vendor review meeting",
         "Book a meeting slot and send the calendar invite.", "Omar",
         today + timedelta(days=9), ""),
    ]
    for client, title, desc, owner, due, hint in samples:
        create_task(conn, client=client, title=title, description=desc,
                    owner=owner,
                    due_date=due.isoformat() if due else None,
                    priority_hint=hint,
                    internal_notes="Demo note: never appears in drafts.")
    return len(samples)


def create_app(db_path: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get(
        "OCT_DB", os.path.join(os.path.dirname(__file__), "control_tower.db"))
    app.config["DEMO_MODE"] = os.environ.get("DEMO_MODE") == "1"

    def conn():
        return db.connect(app.config["DB_PATH"])

    def enrich(task):
        task = dict(task)
        task["sla"] = sla_status(task)
        return task

    @app.before_request
    def demo_read_only():
        if app.config.get("DEMO_MODE") and request.method not in (
                "GET", "HEAD", "OPTIONS"):
            msg = ("Read-only demo: changes are disabled. Run locally to "
                   "try intake, CSV import, and approvals.")
            if request.path.startswith("/api/"):
                return jsonify(error=msg), 403
            return Response(msg, status=403, mimetype="text/plain")

    @app.get("/")
    def dashboard():
        c = conn()
        tasks = [enrich(t) for t in db.list_tasks(c)]
        status = request.args.get("status")
        priority = request.args.get("priority")
        shown = [t for t in tasks
                 if (not status or t["status"] == status)
                 and (not priority or t["priority"] == priority)]
        return render_template(
            "dashboard.html", tasks=shown,
            by_status=Counter(t["status"] for t in tasks),
            by_priority=Counter(t["priority"] for t in tasks),
            by_flag=Counter(t["sla"]["flag"] for t in tasks),
            total=len(tasks))

    @app.get("/tasks/new")
    def new_task():
        return render_template("new_task.html")

    @app.post("/tasks")
    def create_task_form():
        form = request.form
        if not form.get("client") or not form.get("title"):
            abort(400, "client and title are required")
        task = create_task(
            conn(), client=form["client"], title=form["title"],
            description=form.get("description", ""),
            owner=form.get("owner", ""),
            due_date=form.get("due_date") or None,
            priority_hint=form.get("priority_hint", ""),
            internal_notes=form.get("internal_notes", ""))
        return redirect(url_for("task_detail", task_id=task["id"]))

    @app.get("/tasks/<int:task_id>")
    def task_detail(task_id):
        c = conn()
        task = db.get_task(c, task_id)
        if not task:
            abort(404)
        return render_template("task_detail.html", task=enrich(task),
                               audit=db.list_audit(c, task_id))

    @app.post("/tasks/<int:task_id>/draft")
    def draft(task_id):
        c = conn()
        task = db.get_task(c, task_id) or abort(404)
        make_draft(c, task)
        return redirect(url_for("task_detail", task_id=task_id))

    @app.post("/tasks/<int:task_id>/draft/<action>")
    def draft_action(task_id, action):
        c = conn()
        task = db.get_task(c, task_id) or abort(404)
        if action == "approve":
            from datetime import datetime
            db.update_task(c, task_id, {
                "draft_status": "approved",
                "first_response_at": task["first_response_at"]
                or datetime.now().isoformat(timespec="seconds")})
            db.audit(c, task_id, "draft_approved",
                     "human approved; NOT auto-sent")
        elif action == "reject":
            db.update_task(c, task_id, {"draft_status": "rejected"})
            db.audit(c, task_id, "draft_rejected", "human rejected draft")
        elif action == "edit":
            db.update_task(c, task_id, {
                "draft_text": request.form.get("draft_text", ""),
                "draft_status": "pending"})
            db.audit(c, task_id, "draft_edited",
                     "human edited; back to pending approval")
        else:
            abort(400)
        c.commit()
        return redirect(url_for("task_detail", task_id=task_id))

    @app.post("/tasks/<int:task_id>/status")
    def set_status(task_id):
        c = conn()
        db.get_task(c, task_id) or abort(404)
        new_status = request.form.get("status", "Open")
        if new_status not in ("Open", "In Progress", "Waiting", "Done"):
            abort(400)
        db.update_task(c, task_id, {"status": new_status})
        db.audit(c, task_id, "status_changed", new_status)
        c.commit()
        return redirect(url_for("task_detail", task_id=task_id))

    @app.post("/import")
    def import_csv():
        file = request.files.get("file")
        if not file:
            abort(400, "CSV file required")
        count = import_csv_text(conn(), file.read().decode("utf-8-sig"))
        return redirect(url_for("dashboard", imported=count))

    @app.get("/export.csv")
    def export_csv():
        return Response(export_csv_text(conn()), mimetype="text/csv",
                        headers={"Content-Disposition":
                                 "attachment; filename=tasks.csv"})

    @app.get("/audit")
    def audit_page():
        return render_template("audit.html", rows=db.list_audit(conn()))

    # --- JSON API ---
    @app.post("/api/tasks")
    def api_create():
        data = request.get_json(force=True)
        if not data.get("client") or not data.get("title"):
            return jsonify(error="client and title are required"), 400
        task = create_task(
            conn(), client=data["client"], title=data["title"],
            description=data.get("description", ""),
            owner=data.get("owner", ""), due_date=data.get("due_date"),
            priority_hint=data.get("priority_hint", ""),
            internal_notes=data.get("internal_notes", ""))
        return jsonify(enrich(task)), 201

    @app.get("/api/tasks")
    def api_list():
        return jsonify([enrich(t) for t in db.list_tasks(conn())])

    @app.get("/api/tasks/<int:task_id>")
    def api_get(task_id):
        task = db.get_task(conn(), task_id)
        if not task:
            return jsonify(error="not found"), 404
        return jsonify(enrich(task))

    @app.get("/api/stats")
    def api_stats():
        tasks = [enrich(t) for t in db.list_tasks(conn())]
        return jsonify(
            total=len(tasks),
            by_status=dict(Counter(t["status"] for t in tasks)),
            by_priority=dict(Counter(t["priority"] for t in tasks)),
            by_sla_flag=dict(Counter(t["sla"]["flag"] for t in tasks)))

    if app.config["DEMO_MODE"]:
        c = conn()
        if not db.list_tasks(c):
            seed_demo(c)

    return app


if __name__ == "__main__":
    app = create_app()
    if "--seed" in sys.argv:
        n = seed_demo(db.connect(app.config["DB_PATH"]))
        print(f"Seeded {n} fictional demo tasks.")
    port = int(os.environ.get("PORT", "5000"))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    app.run(host=host, port=port, debug=False)
