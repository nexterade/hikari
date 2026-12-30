"""Shared definitions for dashboard menus."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..ui.paint import ask, say
from ..core.repo import GitRepo
from ..tracking import warning
from ..ui import color, confirm
from ..ui.theme import ACCENT, DIM
from ..core.commit_message import suggest_commit_message
from ..core.secrets import secret_changes

Project = "GitRepo | LocalProject"


@dataclass(frozen=True)
class Operation:
    """One dashboard entry.

    ``run(project)`` performs the whole interactive flow and returns the project (a menu such
    as REPOSITORY may turn a LocalProject into a GitRepo). ``tracked`` is the label stored in
    the action history; ``silent_summary`` is recorded when a flow ends without reporting
    anything itself.
    """

    key: str
    label: str
    description: str
    tracked: str
    run: Callable
    needs_git: bool = False
    needs_remote: bool = False
    silent_summary: str | None = None


def require_git(project, message: str) -> bool:
    """Warn and return False when ``project`` is not a Git repository."""
    if isinstance(project, GitRepo):
        return True
    warning(message)
    return False


def guard_secrets(repo: GitRepo, yes: bool = False) -> bool:
    """False = stop: the pending changes hold secret-like files the user did not approve."""
    found = secret_changes(repo)
    if not found:
        return True
    warning("Mirip file rahasia: " + ", ".join(found[:8]))
    if not yes and confirm("Tetap ikutkan ke commit dan push?"):
        return True
    warning("Cancelled. Nothing was staged or committed. Add these files to .gitignore, then retry.")
    return False


def ask_commit_message(repo: GitRepo, auto: bool = False) -> str:
    """Show the smart suggestion (with reasons) and let the user accept or override it."""
    suggestion = suggest_commit_message(repo)
    say(f"  Suggested message: {color(suggestion.subject, ACCENT)}")
    for reason in suggestion.reasons:
        say(f"    {color('·', DIM)} {color(reason, DIM)}")
    for note in suggestion.warnings:
        warning(note)
    if suggestion.body:
        say(color("    (a short file list will be added as the commit body)", DIM))
    if auto:
        return suggestion.full
    raw = ask("  Commit message [Enter = use suggestion, or type your own]: ").strip()
    if not raw or raw.lower() == "auto":
        return suggestion.full
    return raw
