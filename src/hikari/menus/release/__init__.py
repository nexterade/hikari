"""[6] RELEASE: create releases, or manage GitHub Releases and Git tags."""
from __future__ import annotations

from ...ui.paint import say
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, warning
from ...ui import ask_choice, section
from ..base import Operation
from .create import release_interactive
from .tags import release_manager

__all__ = ["OPERATION", "release_hub", "release_interactive", "release_manager", "run"]


def release_hub(repo) -> None:
    """Combine release creation and release/tag maintenance under dashboard menu 6."""
    say("  [1] Create a release (version tag + optional GitHub Release)")
    say("  [2] Manage GitHub Releases and Git tags")
    say("  [0] Back")
    choice = ask_choice()
    if choice in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to dashboard; no release action performed")
        return
    if choice == "1":
        say("  A release marks a version with a Git tag and may publish release notes to GitHub.")
        release_interactive(repo)
    elif choice == "2":
        if not isinstance(repo, GitRepo):
            warning("Release management requires a Git repository. Initialize Git first.")
            return
        release_manager(repo)
    else:
        warning("Unknown choice. No changes were made.")


def run(repo):
    section("Release")
    release_hub(repo)
    return repo


OPERATION = Operation("6", "RELEASE", "Tags and GitHub releases", "RELEASE", run, needs_git=True,
                      silent_summary="Release hub viewed; no tag or publication change reported")
