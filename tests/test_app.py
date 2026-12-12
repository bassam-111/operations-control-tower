import io

SECRET_NOTE = "INTERNAL-ONLY: client is difficult, margin is thin"


def _create(client, **overrides):
    payload = {"client": "Acme Dental (fictional)",
               "title": "Send revised invoice",
               "description": "Client was charged twice, check billing.",
               "owner": "Bassam", "internal_notes": SECRET_NOTE}
    payload.update(overrides)
    resp = client.post("/api/tasks", json=payload)
    assert resp.status_code == 201
    return resp.get_json()


def test_api_create_and_list(client):
    task = _create(client)
    assert task["category"] == "Billing"
    assert task["status"] == "Open"
    listed = client.get("/api/tasks").get_json()
    assert len(listed) == 1 and listed[0]["id"] == task["id"]
    stats = client.get("/api/stats").get_json()
    assert stats["total"] == 1


def test_api_create_requires_client_and_title(client):
    assert client.post("/api/tasks", json={"title": "x"}).status_code == 400


def test_ambiguous_deadline_task_has_no_invented_date(client):
    task = _create(client, title="Campaign revision",
                   description="Client wants the revision soon, next week maybe")
    assert task["due_date"] is None
    assert task["needs_clarification"] == 1


def test_internal_notes_never_in_draft(client):
    task = _create(client)
    client.post(f"/tasks/{task['id']}/draft")
    detail = client.get(f"/api/tasks/{task['id']}").get_json()
    assert detail["draft_status"] == "pending"
    assert SECRET_NOTE not in detail["draft_text"]
    assert "margin" not in detail["draft_text"]


def test_approval_flow_and_audit_log(client):
    task = _create(client)
    client.post(f"/tasks/{task['id']}/draft")
    client.post(f"/tasks/{task['id']}/draft/approve")
    detail = client.get(f"/api/tasks/{task['id']}").get_json()
    assert detail["draft_status"] == "approved"
    assert detail["first_response_at"]
    audit = client.get("/audit").get_data(as_text=True)
    for action in ["create", "triage", "draft_generated", "draft_approved"]:
        assert action in audit


def test_reject_and_edit_flow(client):
    task = _create(client)
    client.post(f"/tasks/{task['id']}/draft")
    client.post(f"/tasks/{task['id']}/draft/reject")
    assert client.get(f"/api/tasks/{task['id']}").get_json(
    )["draft_status"] == "rejected"
    client.post(f"/tasks/{task['id']}/draft/edit",
                data={"draft_text": "Edited by human"})
    detail = client.get(f"/api/tasks/{task['id']}").get_json()
    assert detail["draft_text"] == "Edited by human"
    assert detail["draft_status"] == "pending"


def test_csv_import_export_roundtrip(client):
    csv_text = ("client,title,description,owner,due_date,priority_hint,"
                "internal_notes\n"
                "BluePeak (fictional),Login error,Portal login broken,"
                "Bassam,,," + SECRET_NOTE + "\n"
                "Northwind (fictional),Schedule meeting,Book a call slot,"
                "Sara,,,\n")
    resp = client.post("/import", data={
        "file": (io.BytesIO(csv_text.encode()), "tasks.csv")},
        content_type="multipart/form-data")
    assert resp.status_code == 302
    assert len(client.get("/api/tasks").get_json()) == 2
    exported = client.get("/export.csv").get_data(as_text=True)
    assert "BluePeak (fictional)" in exported
    assert SECRET_NOTE not in exported  # internal notes never exported


def test_dashboard_renders_counts(client):
    _create(client)
    html = client.get("/").get_data(as_text=True)
    assert "Dashboard" in html and "Acme Dental (fictional)" in html
