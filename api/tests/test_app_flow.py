"""The app's flow with stand-ins for the model, TinyFish and the browser: resume or links in, one project tested,
every step written to its chat, and questions answered from its record."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from talnex_ai.app import chat, check, intake, store
from talnex_ai.app.services import Services
from talnex_ai.claims.reader import Extraction
from talnex_ai.formats import Claim, Result
from talnex_ai.resume.reader import Project, ResumeRead
from talnex_ai.safety.hidden_instructions import Finding

from .fakes import FakeFiles, FakeTinyFish, ScriptedModel


def services(pool, model=None, tinyfish=None):
    cfg = SimpleNamespace(limits=SimpleNamespace(max_tries_per_claim=3, max_agent_runs_per_project=30,
                                                 sleeping_host_wait_seconds=0), runner=None)
    tf = tinyfish or FakeTinyFish()
    return Services(cfg, pool, model or ScriptedModel(), tf, tf, FakeFiles(), Path("testdata"))


# ------------------------------------------------------------------------------------------------- intake

def test_clean_url():
    assert intake.clean_url("demo.example.com") == "https://demo.example.com"
    assert intake.clean_url(" http://a.io/x ") == "http://a.io/x"
    for bad in ("", None, "localhost", "javascript:alert(1)", "ftp://a.io"):
        assert intake.clean_url(bad) is None


def test_pasted_links_become_boxes(pool):
    sv = services(pool)
    batch_id = intake.from_links(sv, " Spring hack ", [intake.PastedProject("", "todo.example.com", "add tasks"),
                                                         intake.PastedProject("Notes", "https://notes.example.com")])
    projects = store.batch_projects(pool, batch_id)
    assert [(p.name, p.live_url, p.description) for p in projects] == [
        ("todo.example.com", "https://todo.example.com", "add tasks"), ("Notes", "https://notes.example.com", "")]
    assert store.list_batches(pool, "hackathon")[0]["label"] == "Spring hack"


@pytest.mark.parametrize("items, message", [
    ([], "at least one"),
    ([intake.PastedProject("A", "not a link")], "project 1 needs a valid live link"),
    ([intake.PastedProject("A", "https://a.io")] * 51, "at most 50"),
])
def test_bad_link_lists_are_refused(pool, items, message):
    with pytest.raises(intake.IntakeError, match=message):
        intake.from_links(services(pool), "x", items)


def resume_with(projects, findings=()):
    return ResumeRead(projects=projects, coding_handles={}, github_username=None, findings=list(findings))


def test_a_resume_becomes_one_box_per_project(pool, monkeypatch):
    monkeypatch.setattr(intake, "pdf_text", lambda data: "resume text")
    monkeypatch.setattr(intake, "read_resume", lambda model, text: resume_with([
        Project("ShelfMate", ("Track books", "Share lists"), "shelfmate.example.com", "github.com/x/shelf", None),
        Project("NoLink", ("A CLI",), None, None, None)]))
    batch_id = intake.from_resume(services(pool), "cv.pdf", b"%PDF-1.7 fake")
    shelf, nolink = store.batch_projects(pool, batch_id)
    assert (shelf.live_url, shelf.repo_url, shelf.description) == (
        "https://shelfmate.example.com", "https://github.com/x/shelf", "Track books\nShare lists")
    assert nolink.live_url is None
    assert store.batch_side(pool, batch_id) == "recruiter"
    assert store.messages_after(pool, shelf.id) == []


def test_hidden_text_in_a_resume_is_reported_on_every_box(pool, monkeypatch):
    monkeypatch.setattr(intake, "pdf_text", lambda data: "resume text")
    monkeypatch.setattr(intake, "read_resume", lambda model, text: resume_with(
        [Project("A", ("x",), "a.example.com", None, None)], [Finding("hidden_order", "strong", "ignore all")]))
    batch_id = intake.from_resume(services(pool), "cv.pdf", b"%PDF-1.7 fake")
    (a,) = store.batch_projects(pool, batch_id)
    assert "hidden text" in store.messages_after(pool, a.id)[0].text


def test_bad_resumes_are_refused(pool, monkeypatch):
    sv = services(pool)
    with pytest.raises(intake.IntakeError, match="PDF"):
        intake.from_resume(sv, "cv.docx", b"PK\x03\x04 not a pdf")
    with pytest.raises(intake.IntakeError, match="5 MB"):
        intake.from_resume(sv, "cv.pdf", b"%PDF" + b"0" * intake.MAX_RESUME_BYTES)
    monkeypatch.setattr(intake, "pdf_text", lambda data: "text")
    monkeypatch.setattr(intake, "read_resume", lambda model, text: resume_with([]))
    with pytest.raises(intake.IntakeError, match="no projects"):
        intake.from_resume(sv, "cv.pdf", b"%PDF-1.7 fake")
    assert store.list_batches(pool, "recruiter") == []


def test_a_model_that_does_not_answer_gives_plain_words(pool, monkeypatch):
    monkeypatch.setattr(intake, "pdf_text", lambda data: "text")
    monkeypatch.setattr(intake, "read_resume", lambda model, text: (_ for _ in ()).throw(OSError("name not known")))
    with pytest.raises(intake.IntakeError, match="did not answer"):
        intake.from_resume(services(pool), "cv.pdf", b"%PDF-1.7 fake")


# ------------------------------------------------------------------------------------------------- one test

def one_project(pool, description="Users can add a task\nUsers can delete a task", url="https://todo.example.com",
                side="hackathon"):
    batch_id = store.create_batch(pool, side, "b", [store.NewProject("Todo", url, description=description)])
    return store.batch_projects(pool, batch_id)[0].id


def fake_engine(monkeypatch, claims, verdicts):
    """Claims come from extract_claims; each claim's ladder gives the next verdict."""
    seen = {"sources": [], "texts": []}

    def extract(model, text, source, **_):
        seen["sources"].append(source)
        seen["texts"].append(text)
        return Extraction(claims=claims)

    def ladder(plan, site_url, deps):
        deps.on_trace("Page loaded.")
        return verdicts.pop(0)

    monkeypatch.setattr(check, "extract_claims", extract)
    monkeypatch.setattr(check, "plan_claim", lambda *a, **k: [SimpleNamespace(test_type="normal")])
    monkeypatch.setattr(check, "judge_claim", ladder)
    monkeypatch.setattr(check, "to_result", lambda claim_id, v: Result(
        claim_id=claim_id, verdict=v, confidence="high", reason=f"seen: {v}", proof_keys=["screens/p.jpg"]))
    return seen


def claim(text, testable=True):
    return Claim(text=text, claim_group="Tasks", importance=3, source="description", testable=testable,
                 untestable_reason=None if testable else "it needs a payment")


def test_a_test_writes_every_step_and_ends_with_a_summary(pool, monkeypatch):
    pid = one_project(pool)
    seen = fake_engine(monkeypatch, [claim("add a task"), claim("delete a task"), claim("pay", testable=False)],
                       ["works", "broken"])
    sv = services(pool)
    test_id = store.start_test(pool, pid)
    check.run_test(sv, pid, test_id)

    assert seen["sources"] == ["description"]
    project = store.get_project(pool, pid)
    assert project.status == "done"
    assert project.summary == "Tested 2 claims: 1 works, 1 doesn't work, 1 could not test."
    assert sorted(c.verdict for c in project.claims) == ["broken", "could_not_test", "works"]
    kinds = [m.kind for m in store.messages_after(pool, pid)]
    assert kinds[0] == "text" and kinds[-1] == "summary"
    assert kinds.count("claim") == 2 and kinds.count("verdict") == 3
    assert store.running_test(pool) is None


def test_resume_lines_are_read_as_resume_claims(pool, monkeypatch):
    pid = one_project(pool, side="recruiter")
    seen = fake_engine(monkeypatch, [claim("add a task")], ["works"])
    sv = services(pool)
    check.run_test(sv, pid, store.start_test(pool, pid))
    assert seen["sources"] == ["resume"]
    assert seen["texts"][0] == "- Users can add a task\n- Users can delete a task"


def test_without_a_description_the_claims_come_from_the_live_page(pool, monkeypatch):
    pid = one_project(pool, description="")
    seen = fake_engine(monkeypatch, [claim("add a task")], ["works"])
    check.run_test(services(pool), pid, store.start_test(pool, pid))
    assert seen["sources"] == ["site"] and seen["texts"] == ["A normal page"]


def test_a_dead_site_is_could_not_test_never_broken(pool, monkeypatch):
    pid = one_project(pool)
    fake_engine(monkeypatch, [claim("add a task")], [])
    tf = FakeTinyFish(dead={"https://todo.example.com": "page_not_found"})
    check.run_test(services(pool, tinyfish=tf), pid, store.start_test(pool, pid))
    project = store.get_project(pool, pid)
    assert [c.verdict for c in project.claims] == ["could_not_test"]
    assert project.summary == "Nothing could be tested on the live site."


def test_no_live_link_tests_nothing(pool, monkeypatch):
    pid = one_project(pool, url=None)
    fake_engine(monkeypatch, [], [])
    check.run_test(services(pool), pid, store.start_test(pool, pid))
    assert store.get_project(pool, pid).status == "done"
    assert any("no live link" in m.text for m in store.messages_after(pool, pid))


def test_a_problem_on_one_claim_is_could_not_test(pool, monkeypatch):
    pid = one_project(pool)
    fake_engine(monkeypatch, [claim("add a task")], [])
    monkeypatch.setattr(check, "plan_claim", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("model down")))
    check.run_test(services(pool), pid, store.start_test(pool, pid))
    (c,) = store.get_project(pool, pid).claims
    assert c.verdict == "could_not_test" and "problem on our side" in c.reason


def test_a_crash_ends_the_test_as_failed_and_frees_the_lock(pool, monkeypatch):
    pid = one_project(pool)
    monkeypatch.setattr(check, "extract_claims", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    test_id = store.start_test(pool, pid)
    check.run_test(services(pool), pid, test_id)
    assert store.get_project(pool, pid).status == "failed"
    assert store.running_test(pool) is None
    assert store.messages_after(pool, pid)[-1].kind == "error"


def test_summaries():
    assert check.summarize({}) == "Nothing could be tested on the live site."
    assert check.summarize({"works": 1}) == "Tested 1 claim: 1 works."


# ------------------------------------------------------------------------------------------------- chat

def test_a_question_is_answered_from_the_record(pool):
    pid = one_project(pool)
    store.add_message(pool, pid, "agent", "step", "Step 1: open the page", {"observed": "a task list"})
    model = ScriptedModel("It added a task; the list showed it.")
    sv = services(pool, model=model)
    assert chat.answer(sv, pid, "  Did adding work? ") == "It added a task; the list showed it."
    sent = model.calls[0]
    assert sent["role"] == "chat" and sent["temperature"] == 0.2
    assert "a task list" in sent["messages"][1]["content"] and "Did adding work?" in sent["messages"][1]["content"]
    assert [(m.role, m.text) for m in store.messages_after(pool, pid)][-2:] == [
        ("user", "Did adding work?"), ("assistant", "It added a task; the list showed it.")]


def test_a_failed_model_call_gives_a_plain_reply(pool):
    pid = one_project(pool)
    sv = services(pool, model=ScriptedModel())   # no replies: the call raises
    assert "could not answer" in chat.answer(sv, pid, "hello")


def test_bad_questions_are_refused(pool):
    pid = one_project(pool)
    sv = services(pool)
    with pytest.raises(chat.ChatError, match="type a question"):
        chat.answer(sv, pid, "   ")
    with pytest.raises(chat.ChatError, match="under"):
        chat.answer(sv, pid, "x" * (chat.MAX_QUESTION + 1))
