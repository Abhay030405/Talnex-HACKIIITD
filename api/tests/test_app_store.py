"""The app's data layer: batches and project boxes, claims and results, one test at a time, and the chat."""
import pytest

from talnex_ai.app import store
from talnex_ai.db.migrate import migrate
from talnex_ai.formats import Claim, Result


def make_batch(pool, side="hackathon", n=2):
    projects = [store.NewProject(name=f"App {i}", live_url=f"https://app{i}.example.com", description=f"does {i}")
                for i in range(n)]
    batch_id = store.create_batch(pool, side, "TalNex test batch", projects)
    return batch_id, [p.id for p in store.batch_projects(pool, batch_id)]


def test_migrations_run_twice_without_harm(pool):
    migrate(pool)
    migrate(pool)
    with pool.connection() as conn:
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] >= 1


def test_a_batch_keeps_its_boxes_in_order_and_side(pool):
    batch_id, ids = make_batch(pool, "recruiter", 3)
    projects = store.batch_projects(pool, batch_id)
    assert [p.name for p in projects] == ["App 0", "App 1", "App 2"]
    assert all(p.status == "new" for p in projects)
    assert store.batch_side(pool, batch_id) == "recruiter"
    assert store.project_side(pool, ids[0]) == "recruiter"
    store.set_project_status(pool, ids[0], "done")
    store.start_test(pool, ids[1])
    listed = store.list_batches(pool, "recruiter")
    assert listed[0]["id"] == batch_id and listed[0]["projects"] == 3
    assert (listed[0]["tested"], listed[0]["testing"], listed[0]["stopped"]) == (1, 1, 0)
    assert store.list_batches(pool, "hackathon") == []


def test_claims_and_results_replace_earlier_ones(pool):
    _, (pid, _) = make_batch(pool)
    claim = Claim(text="users can add a task", claim_group="Tasks", importance=3, source="description")
    first = store.replace_claims(pool, pid, [claim])
    store.save_result(pool, Result(claim_id=first[0].id, verdict="works", confidence="high", reason="seen",
                                   proof_keys=["screens/a.jpg"]))
    view = store.get_project(pool, pid).claims[0]
    assert (view.verdict, view.proof_keys) == ("works", ["screens/a.jpg"])
    store.save_result(pool, Result(claim_id=first[0].id, verdict="partly_works", confidence="medium", reason="x"))
    assert store.get_project(pool, pid).claims[0].verdict == "partly_works"

    second = store.replace_claims(pool, pid, [claim, claim.model_copy(update={"text": "users can delete a task"})])
    claims = store.get_project(pool, pid).claims
    assert len(claims) == 2 and all(c.verdict is None for c in claims)
    assert first[0].id not in {c.id for c in second}


def test_only_one_test_runs_at_a_time(pool):
    _, (a, b) = make_batch(pool)
    test_a = store.start_test(pool, a)
    assert store.get_project(pool, a).status == "testing"
    with pytest.raises(store.Busy):
        store.start_test(pool, b)
    assert store.get_project(pool, b).status == "new"     # the refused start changed nothing

    running = store.running_test(pool)
    assert (running["id"], running["project_id"], running["side"]) == (test_a, a, "hackathon")
    store.set_live_key(pool, test_a, "live/frame.jpg")
    assert store.running_test(pool)["live_key"] == "live/frame.jpg"

    store.finish_test(pool, test_a, "done")
    assert store.running_test(pool) is None
    store.finish_test(pool, test_a, "failed")              # a finished test is never finished again
    with pool.connection() as conn:
        assert conn.execute("SELECT status, live_key FROM tests WHERE id = %s", (test_a,)).fetchone() == ("done", None)
    store.start_test(pool, b)                              # now the next one may start


def test_a_test_left_running_by_a_dead_process_is_stopped(pool):
    _, (a, _) = make_batch(pool)
    store.start_test(pool, a)
    assert store.stop_abandoned_tests(pool) == 1
    assert store.running_test(pool) is None
    assert store.get_project(pool, a).status == "failed"
    assert store.stop_abandoned_tests(pool) == 0


def test_messages_come_back_in_order_after_an_id(pool):
    _, (a, b) = make_batch(pool)
    first = store.add_message(pool, a, "agent", "text", "Starting")
    store.add_message(pool, b, "agent", "text", "another project")
    second = store.add_message(pool, a, "agent", "step", "Step 1: open", {"proof_key": "screens/1.jpg"})
    got = store.messages_after(pool, a)
    assert [m.id for m in got] == [first, second]
    assert got[1].data == {"proof_key": "screens/1.jpg"} and got[1].kind == "step"
    assert [m.id for m in store.messages_after(pool, a, first)] == [second]
