from datetime import datetime, timedelta, timezone

import pytest

from pomo.db import Session
from pomo.stats import ascii_bar_chart, per_day, per_task


def _session(task: str, when: datetime, *, duration_s: int = 1500) -> Session:
    return Session(
        id=0,
        task=task,
        duration_s=duration_s,
        started_at=when,
        ended_at=when + timedelta(seconds=duration_s),
        status="done",
    )


def test_per_day_includes_empty_days() -> None:
    today = datetime.now(tz=timezone.utc)
    sessions = [_session("a", today), _session("b", today)]
    result = per_day(sessions, days=3)
    assert len(result) == 3
    assert result[-1].count == 2  # today bucket
    assert result[0].count == 0  # two days ago


def test_per_day_drops_old_sessions() -> None:
    today = datetime.now(tz=timezone.utc)
    old = today - timedelta(days=10)
    sessions = [_session("a", today), _session("old", old)]
    result = per_day(sessions, days=3)
    total = sum(b.count for b in result)
    assert total == 1


def test_per_day_invalid_days() -> None:
    with pytest.raises(ValueError):
        per_day([], days=0)


def test_per_task_sorted_by_seconds() -> None:
    today = datetime.now(tz=timezone.utc)
    sessions = [
        _session("write", today, duration_s=1500),
        _session("write", today, duration_s=1500),
        _session("read", today, duration_s=1800),
    ]
    result = per_task(sessions)
    assert result[0].task == "write"  # 3000s
    assert result[1].task == "read"   # 1800s
    assert result[0].count == 2


def test_per_task_untagged_label() -> None:
    today = datetime.now(tz=timezone.utc)
    sessions = [_session("", today)]
    result = per_task(sessions)
    assert result[0].task == "(untagged)"


def test_ascii_bar_chart_lengths() -> None:
    today = datetime.now(tz=timezone.utc)
    sessions = [_session("a", today)] * 4
    buckets = per_day(sessions, days=2)
    lines = ascii_bar_chart(buckets, width=10)
    assert len(lines) == 2
    # Today's bar should be at full width (it's the max).
    assert "█" * 10 in lines[-1]


def test_ascii_bar_chart_empty() -> None:
    assert ascii_bar_chart([]) == []
