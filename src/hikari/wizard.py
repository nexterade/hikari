"""The interactive dashboard loop (what ``hikari`` runs without a subcommand)."""
from __future__ import annotations

from ._version import get_version
from .core.errors import GitError
from .core.history import record_action
from .core.journal import track
from .core.repo import GitRepo
from .menus import BY_KEY, OPERATIONS
from .snapshot import dashboard_snapshot
from .tracking import ACTIVE_ACTION_RESULT, PENDING_DETAIL, error, set_action_outcome, warning
from .trust import ensure_trusted
from .ui import banner, clear_screen, footer, menu, pause, spinner


def _target_context(repo) -> dict:
    version, source = repo.local_version()
    return {
        "name": repo.name,
        "root": str(repo.root),
        "branch": repo.branch(),
        "remote": repo.remote(),
        "version": version,
        "version_source": source,
    }


def run_operation(repo, key: str):
    """Run one operation with outcome tracking; returns the (possibly new) project."""
    op = BY_KEY[key]
    record_action(repo.root, op.tracked, "STARTED", "Action flow started")
    result = {"status": "SUCCESS", "detail": PENDING_DETAIL}
    token = ACTIVE_ACTION_RESULT.set(result)
    try:
        if op.needs_git and not isinstance(repo, GitRepo):
            warning("This operation requires a Git repository. Use [7] REPOSITORY to initialize Git first.")
            set_action_outcome("BLOCKED", "Requires Git; initialize the target repository first")
        else:
            with track(repo, op.tracked) as entry:
                try:
                    repo = op.run(repo) or repo
                    if result["detail"] == PENDING_DETAIL:
                        set_action_outcome("SUCCESS", op.silent_summary or f"{op.tracked} flow completed")
                finally:
                    entry.update(status=result["status"], detail=result["detail"], repo=repo)
        if result["detail"] == PENDING_DETAIL:
            set_action_outcome("SUCCESS", op.silent_summary or f"{op.tracked} flow completed")
    except (GitError, ValueError) as exc:
        set_action_outcome("FAILED", str(exc))
        error(str(exc))
    except Exception as exc:
        set_action_outcome("FAILED", f"Unexpected {type(exc).__name__}: {exc}")
        raise
    finally:
        record_action(repo.root, op.tracked, result["status"], result["detail"])
        ACTIVE_ACTION_RESULT.reset(token)
    return repo


def run_wizard(repo) -> None:
    # The banner is intentionally rendered once per screen; repainting it on every loop makes
    # terminal scrollback look like the console duplicated itself on mobile terminals.
    version = get_version()
    clear_screen()
    banner(version)
    while True:
        if isinstance(repo, GitRepo) and not ensure_trusted(repo):
            return
        with spinner("Reading project"):
            snapshot = dashboard_snapshot(repo)
        choice = menu(
            OPERATIONS,
            is_git=isinstance(repo, GitRepo),
            has_remote=repo.has_remote() if isinstance(repo, GitRepo) else False,
            snapshot=snapshot,
            target_context=_target_context(repo),
            version=version,
        )
        if choice == "0":
            footer()
            return
        repo = run_operation(repo, choice)
        footer()
        pause()
        clear_screen()
        banner(version)
