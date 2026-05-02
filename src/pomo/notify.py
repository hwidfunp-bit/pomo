"""Best-effort cross-platform desktop notifications."""

from __future__ import annotations

import shutil
import subprocess
import sys


def notify(title: str, body: str = "") -> None:
    """Try to fire a desktop notification, falling back silently to a terminal bell."""
    try:
        if sys.platform == "linux" and shutil.which("notify-send"):
            subprocess.run(
                ["notify-send", "-a", "pomo", title, body],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        if sys.platform == "darwin":
            # AppleScript fallback for macOS.
            script = f'display notification "{body}" with title "{title}"'
            subprocess.run(
                ["osascript", "-e", script],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
    except Exception:
        pass

    # Terminal bell fallback — works basically everywhere.
    try:
        sys.stderr.write("\a")
        sys.stderr.flush()
    except Exception:
        pass
