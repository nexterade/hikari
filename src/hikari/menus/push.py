"""[4] PUSH: publish commits, with an explicit commit+push path for dirty trees."""
from __future__ import annotations

import time

from ..ui.paint import ask, say
from ..core.repo import GitRepo
from ..core.report import push_plan, push_plan_text, push_result_text
from ..tracking import success, warning
from ..ui import section, spinner
from .base import Operation, ask_commit_message, guard_secrets


def publish(repo: GitRepo) -> None:
    """Show what will be uploaded, push, then report what happened."""
    plan = push_plan(repo)
    say(push_plan_text(plan))
    started = time.monotonic()
    with spinner(f"Pushing {plan['count']} commit(s) to origin"):
        repo.push()
    say(push_result_text(plan, time.monotonic() - started))


def push_interactive(repo: GitRepo) -> None:
    """Publish commits, offering an explicit commit+push path for dirty trees."""
    if not repo.has_remote():
        warning("No remote configured. PUSH requires an origin remote.")
        return

    status = repo.status_porcelain()
    if not status:
        publish(repo)
        success("Local commits pushed to remote. Working tree is clean.")
        return

    say(repo.scan_text())
    warning("Uncommitted changes detected.")
    say("  PUSH normally publishes existing commits only.")
    say()
    say("  [1] Commit changes + push")
    say("  [2] Push existing commits only")
    say("  [0] Cancel")
    choice = ask("  ❯ ").strip()

    if choice == "0" or not choice:
        warning("Push cancelled. No changes were made.")
        return

    if choice == "2":
        publish(repo)
        success("Existing commits pushed to remote. Uncommitted changes remain local.")
        return

    if choice != "1":
        warning("Unknown choice. Push cancelled.")
        return

    if not guard_secrets(repo):
        return
    message = ask_commit_message(repo)
    say(f"  Commit message: {message}")
    warning("This will stage all detected changes, create a local commit, and push it to the configured remote.")
    if ask("  Commit + push? [y/N] ").strip().lower() not in {"y", "yes"}:
        warning("Commit + push cancelled. No changes were committed or uploaded.")
        return
    with spinner("Staging changes"):
        repo.add_all()
    with spinner("Creating commit"):
        repo.commit(message)
    publish(repo)

    if repo.status_porcelain():
        warning("Push completed, but the working tree still has changes.")
    else:
        success("Changes committed and pushed. Working tree is clean.")


def run(repo):
    section("Push")
    say("  Push sends saved local commits to the configured remote. Uncommitted file edits are not "
          "included unless you explicitly choose commit + push.")
    push_interactive(repo)
    return repo


OPERATION = Operation("4", "PUSH", "Publish local commits", "PUSH", run, needs_git=True, needs_remote=True,
                      silent_summary="Push flow ended without a reported publish result")
