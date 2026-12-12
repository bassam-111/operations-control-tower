"""SQLite storage (stdlib sqlite3, no ORM)."""
from __future__ import annotations

import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    owner TEXT DEFAULT '',
    due_date TEXT,
    priority_hint TEXT DEFAULT '',
    internal_notes TEXT DEFAULT '',
    category TEXT DEFAULT 'Internal Ops',
    priority TEXT DEFAULT 'Normal',
    confidence REAL DEFAULT 0.0,
    needs_clarification INTEGER DEFAULT 0,
    status TEXT DEFAULT 'Open',
    draft_text TEXT DEFAULT '',
    draft_status TEXT DEFAULT 'none',
    first_response_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER,
    action TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""

TASK_COLUMNS = ["client", "title", "description", "owner", "due_date",
                "priority_hint", "internal_notes", "category", "priority",
                "confidence", "needs_clarification", "status", "draft_text",
                "draft_status", "first_response_at"]


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def audit(conn: sqlite3.Connection, task_id: int | None, action: str,
          detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log (task_id, action, detail, created_at) "
        "VALUES (?, ?, ?, ?)", (task_id, action, detail, _now()))


def insert_task(conn: sqlite3.Connection, fields: dict) -> int:
    now = _now()
    cols = [c for c in TASK_COLUMNS if c in fields]
    values = [fields[c] for c in cols]
    cur = conn.execute(
        f"INSERT INTO tasks ({', '.join(cols)}, created_at, updated_at) "
        f"VALUES ({', '.join('?' * len(cols))}, ?, ?)",
        (*values, now, now))
    return int(cur.lastrowid)


def update_task(conn: sqlite3.Connection, task_id: int, fields: dict) -> None:
    cols = [c for c in TASK_COLUMNS if c in fields]
    if not cols:
        return
    assignments = ", ".join(f"{c} = ?" for c in cols)
    conn.execute(
        f"UPDATE tasks SET {assignments}, updated_at = ? WHERE id = ?",
        (*[fields[c] for c in cols], _now(), task_id))


def get_task(conn: sqlite3.Connection, task_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def list_tasks(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM tasks ORDER BY "
        "CASE priority WHEN 'Urgent' THEN 0 WHEN 'High' THEN 1 "
        "WHEN 'Normal' THEN 2 ELSE 3 END, "
        "due_date IS NULL, due_date, id").fetchall()
    return [dict(r) for r in rows]


def list_audit(conn: sqlite3.Connection, task_id: int | None = None) -> list[dict]:
    if task_id is None:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT 200").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM audit_log WHERE task_id = ? ORDER BY id",
            (task_id,)).fetchall()
    return [dict(r) for r in rows]
