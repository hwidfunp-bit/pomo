"""SQLite-backed storage for pomo sessions."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task        TEXT NOT NULL DEFAULT '',
    duration_s  INTEGER NOT NULL,
    started_at  TEXT NOT NULL,           -- ISO-8601 UTC
    ended_at    TEXT,                    -- NULL = still running
    status      TEXT NOT NULL DEFAULT 'running'
                CHECK(status IN ('running', 'done', 'cancelled'))
);

CREATE INDEX IF NOT EXISTS idx_sessions_started_at ON sessions(started_at);
CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status);
"""


@dataclass
class Session:
    id: int
    task: str
    duration_s: int
    started_at: datetime
    ended_at: datetime | None
    status: str

    @property
    def is_running(self) -> bool:
        return self.status == "running"


def _row_to_session(row: sqlite3.Row) -> Session:
    return Session(
        id=row["id"],
        task=row["task"],
        duration_s=row["duration_s"],
        started_at=datetime.fromisoformat(row["started_at"]),
        ended_at=(datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None),
        status=row["status"],
    )


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


def get_running(conn: sqlite3.Connection) -> Session | None:
    row = conn.execute(
        "SELECT * FROM sessions WHERE status = 'running' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return _row_to_session(row) if row else None


def start_session(
    conn: sqlite3.Connection,
    *,
    task: str,
    duration_s: int,
    started_at: datetime | None = None,
) -> Session:
    if get_running(conn) is not None:
        raise RuntimeError("a pomodoro is already running; use `pomo done` or `pomo cancel` first")

    started = started_at or _now_utc()
    cur = conn.execute(
        "INSERT INTO sessions(task, duration_s, started_at, status) VALUES (?, ?, ?, 'running')",
        (task, duration_s, started.isoformat()),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_session(row)


def finish_session(
    conn: sqlite3.Connection,
    *,
    status: str,
    ended_at: datetime | None = None,
) -> Session | None:
    if status not in ("done", "cancelled"):
        raise ValueError(f"invalid status: {status!r}")

    running = get_running(conn)
    if running is None:
        return None

    ended = ended_at or _now_utc()
    conn.execute(
        "UPDATE sessions SET status = ?, ended_at = ? WHERE id = ?",
        (status, ended.isoformat(), running.id),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (running.id,)).fetchone()
    return _row_to_session(row)


def recent(conn: sqlite3.Connection, *, limit: int = 20) -> list[Session]:
    rows = conn.execute(
        "SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [_row_to_session(r) for r in rows]


def all_completed(conn: sqlite3.Connection, *, since: datetime | None = None) -> list[Session]:
    """Return all completed sessions (status = 'done') since ``since``."""
    if since is None:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE status = 'done' ORDER BY started_at ASC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE status = 'done' AND started_at >= ? "
            "ORDER BY started_at ASC",
            (since.isoformat(),),
        ).fetchall()
    return [_row_to_session(r) for r in rows]
