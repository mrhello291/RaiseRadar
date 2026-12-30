"""Tell the owner when a scheduled run fails. A failure that only lands in a log file goes unnoticed for weeks."""
from __future__ import annotations

import shutil
import subprocess


class RunProblem(Exception):
    """The run finished and saved what it could, but part of it failed: the page is not fully up to date."""


def desktop(title: str, body: str) -> bool:
    """A desktop notification, where there is a desktop (never raises). Returns whether one was sent."""
    exe = shutil.which("notify-send")
    if not exe:
        return False
    try:
        return subprocess.run([exe, "-a", "RaiseRadar", "-u", "critical", title, body[:400]], timeout=5, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
