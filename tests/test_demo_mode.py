import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import create_app  # noqa: E402


def test_demo_mode_is_read_only_and_seeded(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    app = create_app(str(tmp_path / "demo.db"))
    app.config["TESTING"] = True
    with app.test_client() as c:
        tasks = c.get("/api/tasks").get_json()
        assert len(tasks) == 6  # seeded fictional demo data
        resp = c.post("/api/tasks", json={"client": "X", "title": "Y"})
        assert resp.status_code == 403
        assert "Read-only demo" in resp.get_json()["error"]
        assert c.post("/import", data={}).status_code == 403
        assert len(c.get("/api/tasks").get_json()) == 6
