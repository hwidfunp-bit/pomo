"""Aggregations over completed pomo sessions."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from pomo.db import Session


@dataclass
class DayBucket:
    day: date
    count: int
    seconds: int


@dataclass
class TaskBucket:
    task: str
    count: int
    seconds: int


def _to_local_date(dt: datetime) -> date:
    """Convert a (UTC) datetime to the local calendar date."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().date()


def per_day(sessions: list[Session], *, days: int) -> list[DayBucket]:
    """Return one ``DayBucket`` per of the last ``days`` days, oldest first.

    Days with no sessions are still included (count=0, seconds=0).
    """
    if days <= 0:
        raise ValueError("days must be positive")

    today = datetime.now().astimezone().date()
    window = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    by_day: dict[date, DayBucket] = {d: DayBucket(d, 0, 0) for d in window}

    cutoff = window[0]
    for s in sessions:
        d = _to_local_date(s.started_at)
        if d < cutoff:
            continue
        bucket = by_day.get(d)
        if bucket is None:
            continue
        bucket.count += 1
        bucket.seconds += s.duration_s

    return [by_day[d] for d in window]


def per_task(sessions: list[Session], *, top: int = 10) -> list[TaskBucket]:
    """Return the ``top`` tasks by total time, descending."""
    counts: Counter[str] = Counter()
    seconds: dict[str, int] = defaultdict(int)
    for s in sessions:
        label = s.task or "(untagged)"
        counts[label] += 1
        seconds[label] += s.duration_s

    items = [TaskBucket(t, counts[t], seconds[t]) for t in counts]
    items.sort(key=lambda b: (-b.seconds, -b.count, b.task))
    return items[:top]


def ascii_bar_chart(buckets: list[DayBucket], *, width: int = 30) -> list[str]:
    """Render a simple horizontal ASCII bar chart of session counts per day."""
    if not buckets:
        return []
    max_count = max(b.count for b in buckets) or 1
    lines: list[str] = []
    for b in buckets:
        bar_len = int(round(b.count / max_count * width))
        bar = "█" * bar_len
        lines.append(f"{b.day.isoformat()}  {bar:<{width}}  {b.count}")
    return lines
