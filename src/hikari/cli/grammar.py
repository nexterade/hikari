"""Command-line grammar. Kept free of behavior so it can be tested on its own."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .._version import get_version

COMMANDS = frozenset({
    "status", "scan", "pull", "push", "sync", "force-sync", "release", "release-manager", "undo-redo",
    "action-status", "doctor", "completion", "init", "watch", "notes", "time", "diff", "conflict", "repos",
    "pr", "issue", "actions", "plugins", "gui", "about", "history",
})
# Commands that need an existing Git repository.
GIT_ONLY = frozenset({
    "pull", "push", "sync", "force-sync", "release", "release-manager", "undo-redo", "diff", "conflict",
    "pr", "issue", "actions", "about",
})


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hikari", description="HIKARI ./GIT cyberpunk Git/GitHub workflow console.")
    p.add_argument("--version", action="version",
                   version=f"hikari {get_version()} (python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro})")
    p.add_argument("--path", type=Path, default=Path.cwd(), help="Project path (default: current directory)")
    sub = p.add_subparsers(dest="command")

    for name in ("status", "scan", "pull", "push", "action-status"):
        cmd = sub.add_parser(name)
        if name == "status":
            cmd.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    for name in ("sync", "force-sync"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--yes", action="store_true", help="Skip confirmation")
    sub.add_parser("about", help="review and update the GitHub description and topics")
    hist = sub.add_parser("history", help="show the HIKARI history report and where it is saved")
    hist.add_argument("--dir", help="save reports in this folder from now on")
    sub.add_parser("release-manager", help="view and manage GitHub Releases and Git tags")
    sub.add_parser("undo-redo", help="safely undo commits, redo a revert, or restore unstaged file edits")

    rel = sub.add_parser("release")
    rel.add_argument("kind", nargs="?", choices=("patch", "minor", "major", "notes"), default=None)
    rel.add_argument("--version", dest="version", help="Explicit version, e.g. v1.2.3")
    rel.add_argument("--from", dest="from_ref", help="Starting tag/ref for release notes")
    rel.add_argument("--to", dest="to_ref", default="HEAD", help="Ending tag/ref for release notes")
    rel.add_argument("--from-last-tag", action="store_true", help="Use the latest tag as the starting ref")
    rel.add_argument("--template", choices=("keepachangelog", "simple", "github"), default="keepachangelog")
    rel.add_argument("--write", action="store_true", help="Insert generated notes into CHANGELOG.md")
    rel.add_argument("--current", action="store_true", help="Release the version already declared by the project")
    rel.add_argument("--custom", action="store_true", help="Prompt for a custom target version")
    rel.add_argument("--attach", action="append", default=[], metavar="FILE",
                     help="Upload an extra file (or glob) as a GitHub Release asset; repeatable")
    rel.add_argument("--yes", action="store_true", help="Skip confirmation")

    doctor = sub.add_parser("doctor", help="check local environment prerequisites")
    doctor.add_argument("target", nargs="?", type=Path)
    comp = sub.add_parser("completion", help="print shell completion script")
    comp.add_argument("shell", choices=("bash", "zsh", "fish"))
    init = sub.add_parser("init", help="scaffold a new project")
    init.add_argument("name", type=Path)
    init.add_argument("--template", choices=("python-cli", "python-lib", "empty"), default="python-cli")
    init.add_argument("--git", action="store_true")
    watch = sub.add_parser("watch", help="live-refresh status dashboard")
    watch.add_argument("--interval", type=int, default=2)
    notes = sub.add_parser("notes", help="per-project quick notes")
    notes.add_argument("action", choices=("add", "list", "show", "edit", "clear"))
    notes.add_argument("text", nargs="*")
    timer = sub.add_parser("time", help="per-project time tracking")
    timer.add_argument("action", choices=("start", "stop", "status", "report"))
    timer.add_argument("--week", action="store_true")
    timer.add_argument("--month", action="store_true")
    diff = sub.add_parser("diff", help="show Git diff")
    diff.add_argument("file", nargs="?")
    diff.add_argument("--staged", action="store_true")
    diff.add_argument("--cached", action="store_true")
    diff.add_argument("--stat", action="store_true")
    sub.add_parser("conflict", help="interactive merge conflict resolver")
    repos = sub.add_parser("repos", help="manage multiple repositories")
    repos.add_argument("action", choices=("add", "list", "status", "sync-all", "remove", "doctor"))
    repos.add_argument("target", nargs="?")
    for group in ("pr", "issue", "actions"):
        cmd = sub.add_parser(group, help=f"GitHub {group} management")
        choices = {"pr": ("list", "view", "create", "merge", "close"), "issue": ("list", "view", "create", "close"),
                   "actions": ("list", "view", "logs", "workflows", "run", "rerun", "cancel", "download")}[group]
        cmd.add_argument("action", choices=choices)
        cmd.add_argument("number", nargs="?")
        cmd.add_argument("--title")
        cmd.add_argument("--body")
        cmd.add_argument("--base", help="Target branch (default: the repository default)")
        cmd.add_argument("--fill", action="store_true")
        cmd.add_argument("--squash", action="store_true")
        if group == "actions":
            cmd.add_argument("--ref", help="Branch or tag for 'run'")
            cmd.add_argument("-f", "--field", action="append", default=[], help="Workflow input key=value")
    plugins = sub.add_parser("plugins", help="list locally installed HIKARI plugins")
    plugins.add_argument("action", choices=("list", "info", "reload"), nargs="?", default="list")
    plugins.add_argument("name", nargs="?")
    gui = sub.add_parser("gui", help="local terminal-style web console (files, editor, buttons)")
    gui.add_argument("--port", type=int, default=8737, help="0 picks a free port")
    gui.add_argument("--stop-on-stdin-close", action="store_true", help=argparse.SUPPRESS)
    return p
