"""XDG-style paths for pomo's data files."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """Directory where pomo stores its SQLite database.

    Honours ``XDG_DATA_HOME``; falls back to ``~/.local/share/pomo`` on POSIX
    systems and ``%APPDATA%/pomo`` on Windows.
    """
    override = os.environ.get("POMO_HOME")
    if override:
        return Path(override).expanduser()

    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / "pomo"

    if os.name == "nt":  # pragma: no cover - Windows path
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "pomo"

    return Path.home() / ".local" / "share" / "pomo"


def db_path() -> Path:
    """Full path to the SQLite database file."""
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d / "pomo.db"
