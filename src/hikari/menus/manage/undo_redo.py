"""UNDO / REDO: conservative recovery (revert commits, restore one unstaged file)."""
from __future__ import annotations

from ...ui.paint import ask, say
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, success, warning
from ...ui import ask_choice, confirm


def undo_redo_manager(repo: GitRepo) -> None:
    """Interactive, conservative undo/redo utilities."""
    say("  [1] Undo last commit (creates a revert commit; safe for shared history)")
    say("  [2] Redo last undo (only when HEAD is a Revert commit)")
    say("  [3] Restore one file's unstaged tracked changes")
    say("  [0] Back")
    choice = ask_choice()
    if choice == "0" or not choice:
        set_action_outcome("CANCELLED", "Returned to management menu; no recovery action performed")
        return
    if choice == "1":
        subject = repo.run("log", "-1", "--pretty=%s", check=False)
        if not subject:
            warning("No commit available to undo.")
            return
        say(f"  Latest commit: {subject}")
        warning("Undo creates a new revert commit; it does not erase history.")
        if confirm("Revert the latest commit?"):
            original = repo.undo_last_commit()
            success(f"Undo completed with a new revert commit. Reverted: {original}")
        else:
            warning("Undo cancelled. No changes were made.")
    elif choice == "2":
        subject = repo.run("log", "-1", "--pretty=%s", check=False)
        if not subject.lower().startswith("revert "):
            warning("Redo is available only when HEAD is the undo/revert commit.")
            return
        say(f"  Undo commit to reverse: {subject}")
        warning("Redo creates another commit; it does not rewrite history.")
        if confirm("Redo the last undo?"):
            reverted = repo.redo_last_undo()
            success(f"Redo completed by reverting: {reverted}")
        else:
            warning("Redo cancelled. No changes were made.")
    elif choice == "3":
        paths = repo.tracked_worktree_changes()
        if not paths:
            warning("No unstaged tracked file changes to restore. Staged and untracked files are left untouched.")
            return
        say("  Unstaged tracked changes:")
        for path in paths:
            say(f"    • {path}")
        selected = ask("  Exact file path to restore (blank cancels): ").strip()
        if not selected:
            warning("Restore cancelled. No changes were made.")
            return
        if selected not in paths:
            warning("That file is not in the listed restore candidates. No changes were made.")
            return
        warning("This discards unstaged edits in the selected file. Staged and untracked files are untouched.")
        if confirm(f"Restore unstaged changes in {selected}?"):
            repo.restore_tracked_worktree_file(selected)
            success(f"Restored unstaged changes in {selected}")
        else:
            warning("Restore cancelled. No changes were made.")
    else:
        warning("Unknown choice. No changes were made.")
