from datetime import datetime, timezone
from pathlib import Path

import pytest

from pomo import db


@pytest.fixture
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "pomo.db"


def test_start_session_creates_running_session(db_file: Path) -> None:
    with db.connect(db_file) as conn:
        s = db.start_session(conn, task="write tests", duration_s=1500)
    assert s.task == "write tests"
    assert s.duration_s == 1500
    assert s.is_running is True


def test_cannot_start_two_sessions_at_once(db_file: Path) -> None:
    with db.connect(db_file) as conn:
        db.start_session(conn, task="a", duration_s=60)
    with db.connect(db_file) as conn, pytest.raises(RuntimeError):
        db.start_session(conn, task="b", duration_s=60)


def test_finish_session_marks_done(db_file: Path) -> None:
    started = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
    ended = datetime(2026, 1, 1, 10, 25, tzinfo=timezone.utc)

    with db.connect(db_file) as conn:
        db.start_session(conn, task="x", duration_s=1500, started_at=started)
        finished = db.finish_session(conn, status="done", ended_at=ended)

    assert finished is not None
    assert finished.status == "done"
    assert finished.ended_at == ended


def test_finish_session_no_running_returns_none(db_file: Path) -> None:
    with db.connect(db_file) as conn:
        result = db.finish_session(conn, status="done")
    assert result is None


def test_finish_session_invalid_status_raises(db_file: Path) -> None:
    with db.connect(db_file) as conn:
        db.start_session(conn, task="x", duration_s=60)
        with pytest.raises(ValueError):
            db.finish_session(conn, status="weird")


def test_recent_orders_descending(db_file: Path) -> None:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with db.connect(db_file) as conn:
        db.start_session(
            conn, task="first", duration_s=60, started_at=base.replace(hour=8)
        )
        db.finish_session(conn, status="done", ended_at=base.replace(hour=9))
        db.start_session(
            conn, task="second", duration_s=60, started_at=base.replace(hour=10)
        )
        db.finish_session(conn, status="done", ended_at=base.replace(hour=11))

        rows = db.recent(conn, limit=10)

    assert [s.task for s in rows] == ["second", "first"]


def test_all_completed_filters_by_status_and_since(db_file: Path) -> None:
    old = datetime(2026, 1, 1, tzinfo=timezone.utc)
    new = datetime(2026, 1, 5, tzinfo=timezone.utc)

    with db.connect(db_file) as conn:
        db.start_session(conn, task="old-done", duration_s=60, started_at=old)
        db.finish_session(conn, status="done", ended_at=old)

        db.start_session(conn, task="new-done", duration_s=60, started_at=new)
        db.finish_session(conn, status="done", ended_at=new)

        db.start_session(conn, task="new-cancelled", duration_s=60, started_at=new)
        db.finish_session(conn, status="cancelled", ended_at=new)

        recent_done = db.all_completed(conn, since=datetime(2026, 1, 3, tzinfo=timezone.utc))

    assert [s.task for s in recent_done] == ["new-done"]
