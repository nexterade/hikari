"""[5] SYNC: guided reconciliation, and the explicitly high-risk FORCE SYNC."""
from __future__ import annotations

from datetime import datetime

from ..core.repo import GitRepo
from ..tracking import set_action_outcome, success, warning
from ..ui import ask_choice, confirm, spinner
from .base import Operation, ask_commit_message, guard_secrets


def _commit_all(repo: GitRepo, yes: bool) -> None:
    message = ask_commit_message(repo, auto=yes)
    print(f"  Commit message: {message}")
    with spinner("Staging changes"):
        repo.add_all()
    with spinner("Creating commit"):
        repo.commit(message)


def sync(repo: GitRepo, yes: bool = False) -> None:
    """Commit local work, bring in remote commits, then publish (commit only without origin)."""
    has_remote = repo.has_remote()
    if has_remote:
        repo.require_branch()
        with spinner("Fetching origin"):
            repo.fetch()
    with spinner("Scanning local and remote state" if has_remote else "Scanning local repository state"):
        status = repo.status_porcelain()
    print(repo.scan_text())

    if status:
        question = "Commit and push these changes?" if has_remote else "Commit these local changes? (no remote configured)"
        if not yes and not confirm(question):
            warning("Sync cancelled. No changes were made.")
            return
        if not guard_secrets(repo, yes):
            return
        _commit_all(repo, yes)
    if not has_remote:
        success("Local repository synchronized. Commit created; no remote configured." if status
                else "Local repository is synchronized. No changes to commit.")
        return

    ref = repo.tracking_ref()
    ahead, behind = (repo.ahead_behind(ref) if ref else None) or (0, 0)
    if ref and behind:
        if ahead:
            print(f"  Diverged: {ahead} local / {behind} remote commit(s).")
            if not yes and not confirm(f"Rebase local commits on top of {ref}?"):
                warning("Sync stopped before push. Your commits are kept locally.")
                return
            with spinner("Rebasing"):
                repo.rebase(ref)
        else:
            with spinner("Pulling latest changes"):
                repo.run("merge", "--ff-only", ref)
    if ahead or not ref:
        if not status and not yes and not confirm("Push local commits to origin?"):
            warning("Sync cancelled before push; local commits are not published.")
            return
        with spinner("Pushing to remote"):
            repo.push()
        success("Repository synchronized and changes published.")
    else:
        success("Repository synchronized. Working tree is clean.")


def force_sync(repo: GitRepo, yes: bool = False) -> None:
    warning("FORCE SYNC replaces the local branch with origin (a backup is kept first).")
    with spinner("Fetching origin"):
        repo.fetch()
    plan = repo.force_sync_preview()
    for label, items in (("Local commits to be removed", plan["commits"]), ("Changed/untracked paths", plan["changes"])):
        if items:
            print(f"  {label}: {len(items)}")
            for item in items[:10]:
                print(f"    • {item}")
    if not yes and not confirm("Reset local branch to origin and delete untracked files?"):
        warning("Force sync cancelled. No changes were made.")
        return
    restore: list[str] = []
    if plan["commits"] or plan["changes"]:
        with spinner("Saving a backup"):
            restore = repo.backup_state(datetime.now().strftime("%Y%m%d-%H%M%S"))
    with spinner("Resetting local branch to origin"):
        repo.force_sync()
    success("Local branch synchronized with origin.")
    if restore:
        print("  Restore your previous work with:")
        for step in restore:
            print(f"    {step}")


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
