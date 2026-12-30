"""``hikari`` command-line entry point."""
from __future__ import annotations

import sys
from pathlib import Path

from .._version import get_version
from ..core.errors import GitError
from ..core.journal import track
from ..core.local import LocalProject
from ..core.repo import GitRepo
from ..tracking import ACTIVE_ACTION_RESULT, error
from ..trust import ensure_trusted
from ..wizard import run_wizard
from .handlers import HANDLERS
from .grammar import COMMANDS, GIT_ONLY, build_parser

HIKARI_VERSION = get_version()
VERSION = HIKARI_VERSION

parser = build_parser


def open_project(path: Path, command: str | None):
    """Open ``path`` as a GitRepo, or as a LocalProject when it is a plain folder."""
    try:
        return GitRepo(path)
    except GitError as exc:
        if not str(exc).startswith("not a Git repository"):
            raise
    if command in GIT_ONLY:
        raise GitError("this project is not a Git repository; initialize Git first")
    return LocalProject(path)


# Commands that can change something and therefore go into the history report.
JOURNALED = frozenset({"pull", "push", "sync", "force-sync", "release", "release-manager", "undo-redo", "about",
                       "actions", "pr", "issue", "conflict"})


def run_command(args, repo, path) -> None:
    """Run one subcommand, recording it (with its outcome) when it can change something."""
    if args.command not in JOURNALED:
        HANDLERS[args.command](args, repo, path)
        return
    result = {"status": "SUCCESS", "detail": ""}
    token = ACTIVE_ACTION_RESULT.set(result)
    try:
        with track(repo, args.command.upper()) as entry:
            HANDLERS[args.command](args, repo, path)
            entry.update(status=result["status"], detail=result["detail"])
    finally:
        ACTIVE_ACTION_RESULT.reset(token)


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and not argv[0].startswith("-") and argv[0] not in COMMANDS:
        argv = ["--path", argv[0], *argv[1:]]  # `hikari ~/project` shorthand
    args = build_parser().parse_args(argv)
    try:
        path = args.path.expanduser().resolve()
        if args.command == "doctor":
            from ..commands.doctor import run
            raise SystemExit(run(args.target or path))
        if args.command == "completion":
            from ..commands.completion import render
            print(render(args.shell), end="")
            return
        if args.command == "gui":
            from ..gui.server import serve
            serve(path, args.port, args.stop_on_stdin_close)
            return
        if args.command == "init":
            from ..commands.init import create_project
            print(f"Created project: {create_project(args.name, args.template, args.git)}")
            print("Next: cd into the project and start building.")
            return
        repo = open_project(path, args.command)
        if not args.command:
            run_wizard(repo)
            return
        needs_git = args.command in GIT_ONLY | {"status", "scan", "watch", "action-status", "release-manager"}
        if needs_git and isinstance(repo, GitRepo) and not ensure_trusted(repo):
            raise SystemExit(1)
        run_command(args, repo, path)
    except (KeyboardInterrupt, EOFError):
        print("\nDibatalkan.")
        raise SystemExit(130)
    except (GitError, ValueError, RuntimeError, OSError) as exc:
        error(str(exc))
        raise SystemExit(1)


__all__ = ["COMMANDS", "HIKARI_VERSION", "VERSION", "build_parser", "main", "open_project", "parser"]
