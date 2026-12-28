"""[4] PUSH: publish commits, with an explicit commit+push path for dirty trees."""
from __future__ import annotations

from ..core.repo import GitRepo
from ..tracking import success, warning
from ..ui import section, spinner
from .base import Operation, ask_commit_message, guard_secrets


def push_interactive(repo: GitRepo) -> None:
    """Publish commits, offering an explicit commit+push path for dirty trees."""
    if not repo.has_remote():
        warning("No remote configured. PUSH requires an origin remote.")
        return

    status = repo.status_porcelain()
    if not status:
        with spinner("Publishing local commits"):
            repo.push()
        success("Local commits pushed to remote. Working tree is clean.")
        return

    print(repo.scan_text())
    warning("Uncommitted changes detected.")
    print("  PUSH normally publishes existing commits only.")
    print()
    print("  [1] Commit changes + push")
    print("  [2] Push existing commits only")
    print("  [0] Cancel")
    choice = input("  ❯ ").strip()

    if choice == "0" or not choice:
        warning("Push cancelled. No changes were made.")
        return

    if choice == "2":
        with spinner("Publishing local commits"):
            repo.push()
        success("Existing commits pushed to remote. Uncommitted changes remain local.")
        return

    if choice != "1":
        warning("Unknown choice. Push cancelled.")
        return

    if not guard_secrets(repo):
        return
    message = ask_commit_message(repo)
    print(f"  Commit message: {message}")
    warning("This will stage all detected changes, create a local commit, and push it to the configured remote.")
    if input("  Commit + push? [y/N] ").strip().lower() not in {"y", "yes"}:
        warning("Commit + push cancelled. No changes were committed or uploaded.")
        return
    with spinner("Staging changes"):
        repo.add_all()
    with spinner("Creating commit"):
        repo.commit(message)
    with spinner("Publishing local commits"):
        repo.push()

    if repo.status_porcelain():
        warning("Push completed, but the working tree still has changes.")
    else:
        success("Changes committed and pushed. Working tree is clean.")


def run(repo):
    section("Push")
    print("  Push sends saved local commits to the configured remote. Uncommitted file edits are not "
          "included unless you explicitly choose commit + push.")
    push_interactive(repo)
    return repo


OPERATION = Operation("4", "PUSH", "Publish local commits", "PUSH", run, needs_git=True, needs_remote=True,
                      silent_summary="Push flow ended without a reported publish result")
