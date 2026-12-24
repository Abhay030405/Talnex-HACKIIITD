"""Every read and write the app makes on its own tables (api/migrations/0001_init.sql).

The test engine keeps its own small writers (runs and steps in testing/runner/store.py, the usage log in
db/usage.py); everything else goes through here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Optional, Sequence

from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool

from talnex_ai.formats import Claim, Result

Side = Literal["recruiter", "hackathon"]
SIDES: tuple[Side, ...] = ("recruiter", "hackathon")


class Busy(RuntimeError):
    """Another project is being tested. Only one test runs at a time, across the whole site."""


@dataclass
class NewProject:
    name: str
    live_url: Optional[str]
    repo_url: Optional[str] = None
    description: str = ""


@dataclass
class ClaimView:
    id: str
    text: str
    claim_group: str
    importance: int
    testable: bool
    untestable_reason: Optional[str]
    verdict: Optional[str] = None
    confidence: Optional[str] = None
    reason: Optional[str] = None
    proof_keys: list[str] = field(default_factory=list)


@dataclass
class ProjectView:
    id: str
    batch_id: str
    name: str
    live_url: Optional[str]
    repo_url: Optional[str]
    description: str
    status: str
    summary: Optional[str]
    claims: list[ClaimView] = field(default_factory=list)


@dataclass
class Message:
    id: int
    project_id: str
    test_id: Optional[str]
    role: str
    kind: str
    text: str
    data: dict
    created_at: datetime


# ---------------------------------------------------------------------------------------------- batches, projects

def create_batch(pool: ConnectionPool, side: Side, label: str, projects: Sequence[NewProject]) -> str:
    """One upload or one list of links, with its project boxes, in one transaction."""
    with pool.connection() as conn, conn.transaction():
        batch_id = conn.execute("INSERT INTO batches (side, label) VALUES (%s, %s) RETURNING id::text",
                                (side, label)).fetchone()[0]
        for position, p in enumerate(projects):
            conn.execute(
                """INSERT INTO projects (batch_id, position, name, live_url, repo_url, description)
                   VALUES (%s::uuid, %s, %s, %s, %s, %s)""",
                (batch_id, position, p.name, p.live_url, p.repo_url, p.description))
    return batch_id


def list_batches(pool: ConnectionPool, side: Side, limit: int = 50) -> list[dict[str, Any]]:
    with pool.connection() as conn:
        rows = conn.execute(
            """SELECT b.id::text, b.label, b.created_at, count(p.id),
                      count(p.id) FILTER (WHERE p.status = 'done'),
                      count(p.id) FILTER (WHERE p.status = 'testing'),
                      count(p.id) FILTER (WHERE p.status = 'failed')
                 FROM batches b LEFT JOIN projects p ON p.batch_id = b.id
                WHERE b.side = %s GROUP BY b.id ORDER BY b.created_at DESC LIMIT %s""", (side, limit)).fetchall()
    return [{"id": r[0], "label": r[1], "created_at": r[2], "projects": r[3], "tested": r[4], "testing": r[5],
             "stopped": r[6]} for r in rows]


def batch_side(pool: ConnectionPool, batch_id: str) -> Optional[str]:
    with pool.connection() as conn:
        row = conn.execute("SELECT side FROM batches WHERE id = %s::uuid", (batch_id,)).fetchone()
    return row[0] if row else None


def batch_info(pool: ConnectionPool, batch_id: str) -> Optional[dict[str, Any]]:
    """A batch's side, label and when it was made, or None."""
    with pool.connection() as conn:
        row = conn.execute("SELECT side, label, created_at FROM batches WHERE id = %s::uuid", (batch_id,)).fetchone()
    return {"side": row[0], "label": row[1], "created_at": row[2]} if row else None


_PROJECT_COLUMNS = "id::text, batch_id::text, name, live_url, repo_url, description, status, summary"


def _project(row) -> ProjectView:
    return ProjectView(*row)


def batch_projects(pool: ConnectionPool, batch_id: str) -> list[ProjectView]:
    with pool.connection() as conn:
        rows = conn.execute(f"SELECT {_PROJECT_COLUMNS} FROM projects WHERE batch_id = %s::uuid ORDER BY position",
                            (batch_id,)).fetchall()
    projects = [_project(r) for r in rows]
    for p in projects:
        p.claims = project_claims(pool, p.id)
    return projects


def get_project(pool: ConnectionPool, project_id: str) -> Optional[ProjectView]:
    with pool.connection() as conn:
        row = conn.execute(f"SELECT {_PROJECT_COLUMNS} FROM projects WHERE id = %s::uuid", (project_id,)).fetchone()
    if row is None:
        return None
    project = _project(row)
    project.claims = project_claims(pool, project_id)
    return project


def project_side(pool: ConnectionPool, project_id: str) -> Optional[str]:
    with pool.connection() as conn:
        row = conn.execute("""SELECT b.side FROM projects p JOIN batches b ON b.id = p.batch_id
                               WHERE p.id = %s::uuid""", (project_id,)).fetchone()
    return row[0] if row else None


def set_project_status(pool: ConnectionPool, project_id: str, status: str, summary: Optional[str] = None) -> None:
    with pool.connection() as conn:
        conn.execute("""UPDATE projects SET status = %s, summary = coalesce(%s, summary), updated_at = now()
                         WHERE id = %s::uuid""", (status, summary, project_id))


# ---------------------------------------------------------------------------------------------- claims and results

def replace_claims(pool: ConnectionPool, project_id: str, claims: Sequence[Claim]) -> list[Claim]:
    """Save the project's claims, replacing any from an earlier test (their runs and results go with them)."""
    saved: list[Claim] = []
    with pool.connection() as conn, conn.transaction():
        conn.execute("DELETE FROM claims WHERE project_id = %s::uuid", (project_id,))
        for c in claims:
            claim_id = conn.execute(
                """INSERT INTO claims (project_id, text, claim_group, importance, source, testable, untestable_reason)
                   VALUES (%s::uuid, %s, %s, %s, %s, %s, %s) RETURNING id::text""",
                (project_id, c.text, c.claim_group, c.importance, c.source, c.testable, c.untestable_reason),
            ).fetchone()[0]
            saved.append(c.model_copy(update={"id": claim_id}))
    return saved


def project_claims(pool: ConnectionPool, project_id: str) -> list[ClaimView]:
    with pool.connection() as conn:
        rows = conn.execute(
            """SELECT c.id::text, c.text, c.claim_group, c.importance, c.testable, c.untestable_reason,
                      r.verdict, r.confidence, r.reason, coalesce(r.proof_keys, '{}')
                 FROM claims c LEFT JOIN results r ON r.claim_id = c.id
                WHERE c.project_id = %s::uuid ORDER BY c.importance DESC, c.created_at""", (project_id,)).fetchall()
    return [ClaimView(*r[:9], proof_keys=list(r[9])) for r in rows]


def save_result(pool: ConnectionPool, result: Result) -> None:
    """The final verdict for a claim. Saving again replaces it."""
    with pool.connection() as conn:
        conn.execute(
            """INSERT INTO results (claim_id, verdict, confidence, reason, second_model_agreed, proof_keys)
               VALUES (%s::uuid, %s, %s, %s, %s, %s)
               ON CONFLICT (claim_id) DO UPDATE SET
                   verdict = EXCLUDED.verdict, confidence = EXCLUDED.confidence, reason = EXCLUDED.reason,
                   second_model_agreed = EXCLUDED.second_model_agreed, proof_keys = EXCLUDED.proof_keys,
                   created_at = now()""",
            (result.claim_id, result.verdict, result.confidence, result.reason, result.second_check_agreed,
             result.proof_keys))


# ---------------------------------------------------------------------------------------------- tests

def start_test(pool: ConnectionPool, project_id: str) -> str:
    """Start a test of the project. Raises Busy if any test is already running."""
    try:
        with pool.connection() as conn, conn.transaction():
            test_id = conn.execute("INSERT INTO tests (project_id) VALUES (%s::uuid) RETURNING id::text",
                                   (project_id,)).fetchone()[0]
            conn.execute("UPDATE projects SET status = 'testing', updated_at = now() WHERE id = %s::uuid", (project_id,))
        return test_id
    except UniqueViolation as err:
        raise Busy("another project is being tested; only one test runs at a time") from err


def finish_test(pool: ConnectionPool, test_id: str, status: str, error: Optional[str] = None) -> None:
    with pool.connection() as conn:
        conn.execute("""UPDATE tests SET status = %s, error = %s, live_key = NULL, finished_at = now()
                         WHERE id = %s::uuid AND status = 'running'""", (status, error, test_id))


def set_live_key(pool: ConnectionPool, test_id: str, key: str) -> None:
    with pool.connection() as conn:
        conn.execute("UPDATE tests SET live_key = %s WHERE id = %s::uuid AND live_key IS DISTINCT FROM %s",
                     (key, test_id, key))


def running_test(pool: ConnectionPool) -> Optional[dict[str, Any]]:
    """The one test running now, if any: which project, since when, and its live screen."""
    with pool.connection() as conn:
        row = conn.execute(
            """SELECT t.id::text, t.project_id::text, p.name, b.side, t.live_key, t.started_at
                 FROM tests t JOIN projects p ON p.id = t.project_id JOIN batches b ON b.id = p.batch_id
                WHERE t.status = 'running'""").fetchone()
    if row is None:
        return None
    return {"id": row[0], "project_id": row[1], "project_name": row[2], "side": row[3], "live_key": row[4],
            "started_at": row[5]}


def stop_abandoned_tests(pool: ConnectionPool) -> int:
    """At start-up: a test still "running" lost its process, so it is stopped and its project marked failed."""
    with pool.connection() as conn, conn.transaction():
        rows = conn.execute(
            """UPDATE tests SET status = 'stopped', error = 'the server restarted during the test', live_key = NULL,
                      finished_at = now() WHERE status = 'running' RETURNING project_id""").fetchall()
        for (project_id,) in rows:
            conn.execute("UPDATE projects SET status = 'failed', updated_at = now() WHERE id = %s", (project_id,))
    return len(rows)


# ---------------------------------------------------------------------------------------------- messages

def add_message(pool: ConnectionPool, project_id: str, role: str, kind: str, text: str,
                data: Optional[dict] = None, test_id: Optional[str] = None) -> int:
    with pool.connection() as conn:
        return conn.execute(
            """INSERT INTO messages (project_id, test_id, role, kind, text, data)
               VALUES (%s::uuid, %s::uuid, %s, %s, %s, %s::jsonb) RETURNING id""",
            (project_id, test_id, role, kind, text, json.dumps(data or {}, default=str))).fetchone()[0]


def messages_after(pool: ConnectionPool, project_id: str, after: int = 0, limit: int = 500) -> list[Message]:
    with pool.connection() as conn:
        rows = conn.execute(
            """SELECT id, project_id::text, test_id::text, role, kind, text, data, created_at
                 FROM messages WHERE project_id = %s::uuid AND id > %s ORDER BY id LIMIT %s""",
            (project_id, after, limit)).fetchall()
    return [Message(*r) for r in rows]
