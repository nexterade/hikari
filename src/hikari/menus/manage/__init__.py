"""[9] MANAGE: undo/redo and history/log."""
from __future__ import annotations

from ...ui.paint import say
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, warning
from ...ui import ask_choice, section
from ..base import Operation
from .history import history_log
from .report import history_report
from .undo_redo import undo_redo_manager

__all__ = ["OPERATION", "history_log", "manage_hub", "run", "undo_redo_manager"]


def manage_hub(repo) -> None:
    """Combine recovery controls and history/log inspection."""
    say("  [1] UNDO / REDO — review safe recovery options")
    say("  [2] HISTORY / LOG — inspect commits, tags, and branch divergence")
    say("  [3] HIKARI HISTORY — what HIKARI did (.md / .json report)")
    say("  [0] Back")
    choice = ask_choice()
    if choice in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to dashboard; no management action performed")
        return
    if choice == "3":
        history_report(repo)
        return
    if not isinstance(repo, GitRepo):
        warning("MANAGE actions require Git. Use [7] REPOSITORY to initialize Git first.")
        return
    if choice == "1":
        section("Undo / Redo")
        undo_redo_manager(repo)
    elif choice == "2":
        history_log(repo)
    else:
        warning("Unknown choice. No changes were made.")


def run(repo):
    manage_hub(repo)
    return repo


OPERATION = Operation("9", "MANAGE", "History and recovery", "MANAGE", run, needs_git=True,
                      silent_summary="Management hub returned; no recovery change reported")
