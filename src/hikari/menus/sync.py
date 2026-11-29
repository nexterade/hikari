"""[5] SYNC: guided reconciliation, and the explicitly high-risk FORCE SYNC."""
from __future__ import annotations

from ..core.repo import GitRepo
from ..tracking import set_action_outcome, success, warning
from ..ui import ask_choice, confirm, spinner
from .base import Operation, ask_commit_message


def sync(repo: GitRepo, yes: bool = False) -> None:
    """Synchronize a Git repository, with or without an origin remote.

    A local repository is still a valid synchronization target. When no
    origin exists, SYNC commits local changes but deliberately does not try
    to push to a nonexistent remote. When an origin exists, the normal
    pull/commit/push workflow is used.
    """
    has_remote = repo.has_remote()
    with spinner("Scanning local and remote state" if has_remote else "Scanning local repository state"):
        status = repo.status_porcelain()
    print(repo.scan_text())

    if not status:
        if has_remote:
            with spinner("Pulling latest changes"):
                repo.pull()
            success("Repository synchronized. Working tree is clean.")
        else:
            success("Local repository is synchronized. No changes to commit.")
        return

    if not yes and not confirm(
        "Commit and push these changes?" if has_remote else
        "Commit these local changes? (no remote configured)"
    ):
        warning("Sync cancelled. No changes were made.")
        return

    message = ask_commit_message(repo)
    print(f"  Commit message: {message}")
    with spinner("Staging changes"):
        repo.add_all()
    with spinner("Creating commit"):
        repo.commit(message)

    if has_remote:
        with spinner("Pushing to remote"):
            repo.push()
        success("Repository synchronized and changes published.")
    else:
        success("Local repository synchronized. Commit created; no remote configured.")


def force_sync(repo: GitRepo, yes: bool = False) -> None:
    warning("FORCE SYNC can discard local changes and untracked files.")
    if not yes and not confirm("Reset local branch to origin and delete untracked files?"):
        warning("Force sync cancelled. No changes were made.")
        return
    with spinner("Fetching origin"):
        repo.fetch()
    with spinner("Resetting local branch to origin"):
        repo.force_sync()
    success("Local branch synchronized with origin.")


def sync_hub(repo) -> None:
    """Combine guided sync and the explicitly high-risk force-sync workflow."""
    print("  [1] Guided SYNC (review, reconcile, optional commit/push)")
    print("  [2] FORCE SYNC (HIGH RISK: replace local state with origin)")
    print("  [0] Back")
    choice = ask_choice()
    if choice in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to dashboard; no sync performed")
        return
    if choice == "1":
        print("  Sync guides local/remote reconciliation. HIKARI asks before creating a commit and pushing it.")
        sync(repo)
    elif choice == "2":
        print("  HIGH RISK: this resets the local branch to origin and may delete untracked files.")
        print("  Back up or commit anything important first.")
        force_sync(repo)
    else:
        warning("Unknown choice. No changes were made.")


def run(repo):
    sync_hub(repo)
    return repo


OPERATION = Operation("5", "SYNC", "Reconcile local and remote", "SYNC", run, needs_git=True,
                      silent_summary="Sync flow ended without a reported reconciliation result")
