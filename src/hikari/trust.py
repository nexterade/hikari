"""Detect Git's "dubious ownership" refusal and offer to run the fix from inside HIKARI."""
from __future__ import annotations

import re
import shlex
import subprocess

from .ui.paint import say
from .core.errors import GitError
from .tracking import error, success, warning
from .ui import confirm

_DUBIOUS = re.compile(r"detected dubious ownership in repository at '(.+)'")


def dubious_path(message: str) -> str | None:
    """The folder Git refuses to open, or None when the message is about something else."""
    match = _DUBIOUS.search(message)
    return match.group(1) if match else None


def ensure_trusted(repo) -> bool:
    """True when Git will work in ``repo``; otherwise explain, offer the fix and verify it."""
    try:
        repo.run("rev-parse", "--git-dir")
        return True
    except GitError as exc:
        path = dubious_path(str(exc))
        if path is None:
            raise
    error(f"Git blocked this folder (dubious ownership): {path}")
    say("  The folder belongs to another user, which is normal for Android shared storage.")
    command = ["git", "config", "--global", "--add", "safe.directory", path]
    say(f"  Fix: {shlex.join(command)}")
    say("  Only accept if this folder is yours: Git will then trust its config and hooks.")
    try:
        accepted = confirm("Run this fix now?")
    except (EOFError, OSError):  # no terminal (GUI, pipes): never change the global config silently
        say()
        return False
    if not accepted:
        warning("Cancelled. Your Git configuration was not changed.")
        return False
    proc = subprocess.run(command, text=True, capture_output=True)
    if proc.returncode:
        raise GitError(proc.stderr.strip() or "could not update the global Git configuration")
    repo.run("rev-parse", "--git-dir")
    success("Folder trusted. Continuing.")
    return True
