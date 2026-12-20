"""Applies the database schema: every `api/migrations/NNNN_name.sql` file once, in name order.

The API runs this when it starts. Each file runs in its own transaction and is recorded in `schema_migrations`, so
running it again does nothing. A lock makes two API processes starting together take turns.
"""
from __future__ import annotations

import logging
from pathlib import Path

from psycopg_pool import ConnectionPool

log = logging.getLogger("talnex.migrate")

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
_LOCK_KEY = 7_202_612  # any fixed number; only TalNex takes this advisory lock


def migration_files(folder: Path = MIGRATIONS_DIR) -> list[Path]:
    files = sorted(folder.glob("*.sql"))
    if not files:
        raise RuntimeError(f"no migration files in {folder}")
    return files


def migrate(pool: ConnectionPool, folder: Path = MIGRATIONS_DIR) -> list[str]:
    """Apply the files not applied yet. Returns the names applied now."""
    applied_now: list[str] = []
    with pool.connection() as conn:
        # Autocommit, so each file gets a real transaction of its own and the lock outlives a failed file.
        was_autocommit = conn.autocommit
        if not was_autocommit:
            conn.commit()
            conn.autocommit = True
        try:
            conn.execute("SELECT pg_advisory_lock(%s)", (_LOCK_KEY,))
            try:
                conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                                    name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())""")
                done = {row[0] for row in conn.execute("SELECT name FROM schema_migrations").fetchall()}
                for path in migration_files(folder):
                    if path.name in done:
                        continue
                    with conn.transaction():
                        conn.execute(path.read_text(encoding="utf-8"))
                        conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
                    applied_now.append(path.name)
                    log.info("applied %s", path.name)
            finally:
                conn.execute("SELECT pg_advisory_unlock(%s)", (_LOCK_KEY,))
        finally:
            conn.autocommit = was_autocommit
    return applied_now
