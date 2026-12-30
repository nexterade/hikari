"""[3] PULL: bring remote commits into the current branch (fast-forward only)."""
from __future__ import annotations

from ..ui.paint import say
from ..tracking import success
from ..ui import section, spinner
from .base import Operation


def run(repo):
    section("Pull")
    say("  Pull brings remote commits into your current local branch. Review your changes first; "
          "this is different from a Pull Request (a proposal for review).")
    with spinner("Pulling latest remote state"):
        result = repo.pull()
    success("Repository is up to date." if not result or "up to date" in result.lower() else result)
    return repo


OPERATION = Operation("3", "PULL", "Get remote changes", "PULL", run, needs_git=True, needs_remote=True)
