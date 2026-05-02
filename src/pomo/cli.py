"""Click-based CLI for pomo."""

from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta, timezone

import click
from rich.console import Console
from rich.live import Live
from rich.table import Table

from pomo import __version__, db, stats
from pomo.notify import notify
from pomo.paths import db_path

console = Console()


def _fmt_seconds(seconds: int) -> str:
    """Format seconds as ``h:mm:ss`` or ``mm:ss``."""
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _local(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="pomo")
def main() -> None:
    """pomo — minimalist pomodoro timer with a SQLite log."""


@main.command()
@click.argument("task", nargs=-1)
@click.option(
    "-d",
    "--duration",
    "minutes",
    default=25,
    show_default=True,
    type=click.IntRange(min=1, max=24 * 60),
    help="Length of the pomodoro in minutes.",
)
@click.option(
    "--no-wait",
    is_flag=True,
    help="Don't block on the timer; exit immediately after recording the start.",
)
def start(task: tuple[str, ...], minutes: int, no_wait: bool) -> None:
    """Start a new pomodoro. TASK is an optional free-form label."""
    label = " ".join(task).strip()
    duration_s = minutes * 60

    with db.connect(db_path()) as conn:
        try:
            session = db.start_session(conn, task=label, duration_s=duration_s)
        except RuntimeError as exc:
            console.print(f"[red]error:[/] {exc}")
            sys.exit(1)

    pretty_task = label or "(untagged)"
    console.print(
        f"[bold green]▶[/] started [cyan]{pretty_task}[/] · "
        f"{minutes} min · session #{session.id}"
    )

    if no_wait:
        return

    end_at = time.monotonic() + duration_s
    try:
        with Live(console=console, refresh_per_second=4, transient=True) as live:
            while True:
                remaining = end_at - time.monotonic()
                if remaining <= 0:
                    break
                live.update(
                    f"[bold]{pretty_task}[/]  ⏱  [yellow]{_fmt_seconds(int(remaining))}[/]"
                )
                time.sleep(0.25)
    except KeyboardInterrupt:
        console.print("[yellow]interrupted — leaving session running. "
                      "use `pomo done` or `pomo cancel`.[/]")
        return

    with db.connect(db_path()) as conn:
        finished = db.finish_session(conn, status="done")

    if finished is not None:
        notify("pomo done", f"{pretty_task} · {minutes} min")
        console.print(f"[bold green]✓[/] done — [cyan]{pretty_task}[/]")


@main.command()
def done() -> None:
    """Mark the currently running pomodoro as completed."""
    with db.connect(db_path()) as conn:
        finished = db.finish_session(conn, status="done")
    if finished is None:
        console.print("[yellow]no pomodoro is running[/]")
        sys.exit(1)
    console.print(
        f"[bold green]✓[/] marked done · [cyan]{finished.task or '(untagged)'}[/] "
        f"· {finished.duration_s // 60} min"
    )


@main.command()
def cancel() -> None:
    """Cancel the currently running pomodoro."""
    with db.connect(db_path()) as conn:
        finished = db.finish_session(conn, status="cancelled")
    if finished is None:
        console.print("[yellow]no pomodoro is running[/]")
        sys.exit(1)
    console.print(f"[bold red]✕[/] cancelled · [cyan]{finished.task or '(untagged)'}[/]")


@main.command()
def current() -> None:
    """Show the currently running pomodoro, if any."""
    with db.connect(db_path()) as conn:
        running = db.get_running(conn)
    if running is None:
        console.print("[dim]nothing running[/]")
        return

    started = running.started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    elapsed = datetime.now(tz=timezone.utc) - started
    remaining = timedelta(seconds=running.duration_s) - elapsed
    remaining_s = max(int(remaining.total_seconds()), 0)
    console.print(
        f"[cyan]{running.task or '(untagged)'}[/]  "
        f"started {_local(running.started_at)}  ·  "
        f"remaining [yellow]{_fmt_seconds(remaining_s)}[/]"
    )


@main.command(name="log")
@click.option("-n", "--limit", default=20, show_default=True, help="How many recent sessions.")
def log_cmd(limit: int) -> None:
    """Show recent sessions."""
    with db.connect(db_path()) as conn:
        sessions = db.recent(conn, limit=limit)

    if not sessions:
        console.print("[dim]no sessions yet[/]")
        return

    table = Table(title=f"recent sessions (last {len(sessions)})")
    table.add_column("#", justify="right", style="dim")
    table.add_column("started", style="cyan")
    table.add_column("task")
    table.add_column("len", justify="right")
    table.add_column("status")
    for s in sessions:
        status_style = {
            "done": "[green]done[/]",
            "running": "[yellow]running[/]",
            "cancelled": "[red]cancelled[/]",
        }.get(s.status, s.status)
        table.add_row(
            str(s.id),
            _local(s.started_at),
            s.task or "(untagged)",
            f"{s.duration_s // 60}m",
            status_style,
        )
    console.print(table)


@main.command()
@click.option("--days", default=7, show_default=True, type=click.IntRange(min=1, max=365))
def stats_cmd(days: int) -> None:
    """Show daily counts (bar chart) and top tasks for the last N days."""
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=days)
    with db.connect(db_path()) as conn:
        sessions = db.all_completed(conn, since=cutoff)

    buckets = stats.per_day(sessions, days=days)
    chart = stats.ascii_bar_chart(buckets)

    total_count = sum(b.count for b in buckets)
    total_seconds = sum(b.seconds for b in buckets)

    console.print(
        f"[bold]last {days} days[/]: "
        f"{total_count} pomodoros · {_fmt_seconds(total_seconds)} focused"
    )
    if chart:
        console.print("\n".join(chart))

    tops = stats.per_task(sessions, top=10)
    if tops:
        table = Table(title="top tasks")
        table.add_column("task", style="cyan")
        table.add_column("count", justify="right")
        table.add_column("focused", justify="right")
        for t in tops:
            table.add_row(t.task, str(t.count), _fmt_seconds(t.seconds))
        console.print(table)


@main.command(name="tasks")
@click.option("--top", default=20, show_default=True, type=click.IntRange(min=1, max=200))
def tasks_cmd(top: int) -> None:
    """All-time top tasks by total focused time."""
    with db.connect(db_path()) as conn:
        sessions = db.all_completed(conn)

    tops = stats.per_task(sessions, top=top)
    if not tops:
        console.print("[dim]no completed sessions yet[/]")
        return

    table = Table(title="all-time top tasks")
    table.add_column("task", style="cyan")
    table.add_column("count", justify="right")
    table.add_column("focused", justify="right")
    for t in tops:
        table.add_row(t.task, str(t.count), _fmt_seconds(t.seconds))
    console.print(table)


@main.command(name="path")
def path_cmd() -> None:
    """Print the path to the SQLite database."""
    console.print(str(db_path()))


if __name__ == "__main__":
    main()
