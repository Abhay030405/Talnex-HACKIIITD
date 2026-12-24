"""The HTTP API, with stand-in services: the routes, their errors, and the one-test-at-a-time rule."""
import pytest
from fastapi.testclient import TestClient

from talnex_ai.app import check, intake, main, store

from .test_app_flow import services


@pytest.fixture
def client(pool):
    with TestClient(main.create_app(services(pool)), raise_server_exceptions=False) as c:
        yield c


def paste(client, *urls):
    body = {"label": "TalNex test", "projects": [{"name": f"P{i}", "live_url": u} for i, u in enumerate(urls)]}
    return client.post("/v1/hackathon/batches", json=body)


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_paste_links_then_read_the_batch_and_project(client):
    made = paste(client, "a.example.com", "https://b.example.com")
    assert made.status_code == 201
    batch_id = made.json()["batch_id"]
    assert [b["id"] for b in client.get("/v1/hackathon/batches").json()] == [batch_id]
    assert client.get("/v1/recruiter/batches").json() == []

    batch = client.get(f"/v1/batches/{batch_id}").json()
    assert (batch["side"], batch["label"]) == ("hackathon", "TalNex test")
    assert [p["live_url"] for p in batch["projects"]] == ["https://a.example.com", "https://b.example.com"]
    project = client.get(f"/v1/projects/{batch['projects'][0]['id']}").json()
    assert project["name"] == "P0" and project["status"] == "new" and project["claims"] == []


def test_errors_are_plain_json(client):
    assert paste(client, "not a link").json() == {"error": "project 1 needs a valid live link (https://...)"}
    assert client.get("/v1/nowhere/batches").status_code == 404
    assert client.get("/v1/projects/not-an-id").json() == {"error": "project not found"}
    assert client.get("/v1/projects/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/v1/batches/00000000-0000-0000-0000-000000000000").json() == {"error": "batch not found"}


def test_resume_upload(client, monkeypatch):
    monkeypatch.setattr(intake, "from_resume", lambda sv, name, data: "11111111-1111-1111-1111-111111111111")
    ok = client.post("/v1/recruiter/batches", files={"resume": ("cv.pdf", b"%PDF-1.7", "application/pdf")})
    assert ok.status_code == 201 and ok.json()["batch_id"].startswith("1111")

    def refuse(sv, name, data):
        raise intake.IntakeError("the resume must be a PDF file")

    monkeypatch.setattr(intake, "from_resume", refuse)
    bad = client.post("/v1/recruiter/batches", files={"resume": ("cv.txt", b"hi", "text/plain")})
    assert (bad.status_code, bad.json()) == (400, {"error": "the resume must be a PDF file"})


def test_only_one_test_at_a_time(client, pool, monkeypatch):
    monkeypatch.setattr(check, "run_test", lambda sv, pid, tid: None)   # the test "runs" until finished by hand
    batch = client.get(f"/v1/batches/{paste(client, 'a.example.com', 'b.example.com').json()['batch_id']}").json()
    a, b = (p["id"] for p in batch["projects"])

    started = client.post(f"/v1/projects/{a}/test")
    assert started.status_code == 202
    running = client.get("/v1/tests/running").json()
    assert running["project_id"] == a and running["project_name"] == "P0"
    busy = client.post(f"/v1/projects/{b}/test")
    assert busy.status_code == 409 and "one test runs at a time" in busy.json()["error"]

    store.finish_test(pool, started.json()["test_id"], "done")
    assert client.get("/v1/tests/running").json() is None
    assert client.post(f"/v1/projects/{b}/test").status_code == 202


def test_chat_messages_and_questions(client, pool, monkeypatch):
    batch = client.get(f"/v1/batches/{paste(client, 'a.example.com').json()['batch_id']}").json()
    pid = batch["projects"][0]["id"]
    first = store.add_message(pool, pid, "agent", "text", "Starting")
    store.add_message(pool, pid, "agent", "step", "Step 1", {"proof_key": "screens/1.jpg"})
    got = client.get(f"/v1/projects/{pid}/messages").json()
    assert [m["kind"] for m in got] == ["text", "step"] and got[1]["data"]["proof_key"] == "screens/1.jpg"
    assert len(client.get(f"/v1/projects/{pid}/messages", params={"after": first}).json()) == 1

    monkeypatch.setattr(main.chat, "answer", lambda sv, p, text: f"you asked: {text}")
    assert client.post(f"/v1/projects/{pid}/messages", json={"text": "hi"}).json() == {"answer": "you asked: hi"}
    assert client.post(f"/v1/projects/{pid}/messages", json={"text": "x" * 1001}).status_code == 422


def test_files_are_only_screenshots(client):
    sv = client.app.state.sv
    sv.files.put_bytes("screens/a.jpg", b"jpeg-bytes")
    ok = client.get("/v1/files/screens/a.jpg")
    assert ok.content == b"jpeg-bytes" and ok.headers["content-type"] == "image/jpeg"
    assert client.get("/v1/files/screens/missing.jpg").status_code == 404
    assert client.get("/v1/files/uploads/resume.pdf").status_code == 404
    assert client.get("/v1/files/screens/../uploads/x").status_code == 404


def test_the_stream_sends_saved_messages(client, pool, monkeypatch):
    batch = client.get(f"/v1/batches/{paste(client, 'a.example.com').json()['batch_id']}").json()
    pid = batch["projects"][0]["id"]
    first = store.add_message(pool, pid, "agent", "text", "Starting")
    store.add_message(pool, pid, "agent", "text", "Found 2 claims")
    monkeypatch.setattr(main, "STREAM_POLL_SECONDS", 0.01)
    with client.stream("GET", f"/v1/projects/{pid}/stream", headers={"Last-Event-ID": str(first)}) as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        lines = []
        for line in resp.iter_lines():
            lines.append(line)
            if line.startswith("data:"):
                break
    assert "Found 2 claims" in lines[-1] and "Starting" not in "".join(lines)


def test_an_unexpected_failure_is_plain_json(client, monkeypatch):
    monkeypatch.setattr(main.store, "list_batches", lambda *a: 1 / 0)
    response = client.get("/v1/hackathon/batches")
    assert response.status_code == 500
    assert response.json() == {"error": "Something went wrong on the TalNex server. Try again."}
