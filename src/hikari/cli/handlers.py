"""One handler per CLI subcommand: ``handler(args, repo, path)``.

``doctor``, ``completion`` and ``init`` run before a project is opened (see ``main``).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from ..core.journal import set_report_dir
from ..core.release import next_version
from ..core.repo import GitRepo
from ..core.report import status_detail_text
from ..menus.filebrowser import browse_changes
from ..menus.manage.report import history_report
from ..menus.manage.undo_redo import undo_redo_manager
from ..menus.push import push_interactive
from ..menus.repository import update_about
from ..menus.release import release_interactive, release_manager
from ..menus.status import action_status
from ..menus.sync import force_sync, sync
from ..tracking import success
from ..ui import confirm, say
from .statusjson import status_json


def status(args, repo, path):
    if args.json:
        print(json.dumps(status_json(repo, path), indent=2))
        return
    say(repo.status_text())
    if isinstance(repo, GitRepo):
        say(status_detail_text(repo))


def scan(args, repo, path):
    say(repo.scan_text())
    if sys.stdin.isatty() and sys.stdout.isatty():
        browse_changes(repo)


def pull(args, repo, path):
    result = repo.pull()
    success("Repository is up to date." if "up to date" in result.lower() else result or "Changes pulled.")


def push(args, repo, path):
    push_interactive(repo)


def sync_cmd(args, repo, path):
    sync(repo, args.yes)


def force_sync_cmd(args, repo, path):
    force_sync(repo, args.yes)


def action_status_cmd(args, repo, path):
    action_status(repo)


def about_cmd(args, repo, path):
    update_about(repo)


def history(args, repo, path):
    if args.dir:
        print(f"Report folder: {set_report_dir(args.dir)}")
    history_report(repo, choose_folder=False)


def release_manager_cmd(args, repo, path):
    release_manager(repo)


def undo_redo_cmd(args, repo, path):
    undo_redo_manager(repo)


def write_release_notes(path: Path, notes: str, version: str) -> Path:
    """Insert generated notes at the top of docs/CHANGELOG.md, refusing duplicates."""
    root_log = path / "CHANGELOG.md"
    changelog = root_log if root_log.is_file() else path / "docs" / "CHANGELOG.md"
    changelog.parent.mkdir(parents=True, exist_ok=True)
    existing = changelog.read_text(encoding="utf-8") if changelog.exists() else "# Changelog\n"
    clean = version.lstrip("vV")
    if re.search(rf"^##\s+\[?v?{re.escape(clean)}(?![\w.])", existing, re.M | re.I):
        raise ValueError(f"Changelog already contains ## v{clean}; refusing to duplicate it")
    insert_at = existing.find("\n## ")
    if insert_at < 0:
        updated = existing.rstrip() + "\n\n" + notes.rstrip() + "\n"
    else:
        updated = existing[:insert_at + 1] + notes.rstrip() + "\n\n" + existing[insert_at + 1:]
    changelog.write_text(updated, encoding="utf-8")
    return changelog


def release(args, repo, path):
    if args.kind == "notes":
        from ..commands.release_notes import generate
        notes_version = args.version or repo.local_version()[0]
        if args.write and not notes_version:
            raise ValueError("release notes --write requires --version when project version is not detected")
        notes = generate(path, None if args.from_last_tag else args.from_ref, args.to_ref, args.template,
                         notes_version if args.write else args.version)
        if args.write:
            print(f"Release notes written to {write_release_notes(path, notes, notes_version)}")
        else:
            print(notes)
        return
    version = args.version
    if version is None and args.kind and not args.current and not args.custom:
        local_current, _ = repo.local_version()
        if local_current:
            version = next_version(local_current, args.kind)
    release_interactive(repo, version=version, yes=args.yes, current=args.current, custom=args.custom,
                        attach=args.attach)


def watch(args, repo, path):
    from ..commands.watch import watch as run_watch
    run_watch(lambda: repo.status_text(), args.interval)


def _print_text(content: str) -> None:
    print(content, end="" if content.endswith("\n") else "\n")


def notes(args, repo, path):
    from ..commands import notes as n
    if args.action == "add":
        if not args.text:
            raise ValueError("Usage: hikari notes add <text>")
        print(f"Note added: {n.add(path, ' '.join(args.text))}")
    elif args.action in {"list", "show"}:
        _print_text(n.list_notes(path))
    elif args.action == "edit":
        n.edit(path)
    elif args.action == "clear":
        if confirm("Delete all notes for this project?"):
            print("Notes cleared." if n.clear(path) else "No notes to clear.")
        else:
            print("Cancelled.")


def time_cmd(args, repo, path):
    from ..commands import time as t
    if args.action == "start":
        print("Timer started: " + t.start(path))
    elif args.action == "stop":
        print("Session recorded: " + t.format_duration(t.stop(path)))
    elif args.action == "status":
        state = t.status(path)
        head = ("Active since " + state["active"] + "; ") if state["active"] else "No active session; "
        print(head + f"Total: {t.format_duration(state['duration_seconds'])} across {state['sessions']} sessions")
    else:
        period = "week" if args.week else "month" if args.month else "all"
        data = t.report(path, period=period)
        print(f"{period.title()} total: {t.format_duration(data['duration_seconds'])} across {data['sessions']} sessions")


def diff(args, repo, path):
    from ..commands.diff import get_diff
    print(get_diff(path, args.file, args.staged or args.cached, args.stat), end="")


def conflict(args, repo, path):
    from ..commands.conflict import apply_choice, conflicted_files
    files = conflicted_files(path)
    if not files:
        print("✓ Tidak ada konflik")
        return
    resolved = 0
    for i, file in enumerate(files, 1):
        print(f"File {i}/{len(files)}: {file}\n  [1] Keep local (ours)\n  [2] Keep remote (theirs)\n"
              "  [3] Open in editor\n  [4] Mark as resolved\n  [0] Skip")
        choice = input("❯ ").strip()
        if choice in {"1", "2", "3", "4"} and apply_choice(path, file, choice):
            resolved += 1
    print(f"Resolved {resolved}/{len(files)} files")


def repos(args, repo, path):
    from ..commands import repos as r
    if args.action in {"add", "remove"} and not args.target:
        raise ValueError(f"Usage: hikari repos {args.action} <path>")
    if args.action == "add":
        print("Repository added." if r.add(args.target) else "Repository already registered.")
    elif args.action == "remove":
        if confirm(f"Remove {args.target} from registry?"):
            print("Removed." if r.remove(args.target) else "Not registered.")
    elif args.action == "list":
        for item in r.load()["repos"]:
            print(item["path"])
    elif args.action in {"status", "doctor"}:
        for item in r.load()["repos"]:
            print(f"{item['path']}: {'directory exists' if Path(item['path']).is_dir() else 'MISSING'}")
    elif args.action == "sync-all":
        print("Bulk sync is intentionally not automated yet; run sync per repository after reviewing each project.")


GH_COMMANDS = {
    "pr": {"list": ["pr", "list"], "view": ["pr", "view"], "create": ["pr", "create"],
           "merge": ["pr", "merge"], "close": ["pr", "close"]},
    "issue": {"list": ["issue", "list"], "view": ["issue", "view"], "create": ["issue", "create"],
              "close": ["issue", "close"]},
    "actions": {"list": ["run", "list"], "view": ["run", "view"], "logs": ["run", "view", "--log"],
                "workflows": ["workflow", "list"], "run": ["workflow", "run"], "rerun": ["run", "rerun"],
                "cancel": ["run", "cancel"], "download": ["run", "download"]},
}


def github(args, repo, path):
    from ..commands.github import gh
    needs_number = args.action in {"view", "merge", "close", "logs", "rerun", "cancel", "download"}
    if args.action == "run" and (not args.number or args.number.startswith("-")):
        raise ValueError("Usage: hikari actions run <workflow name, file or id> [--ref BRANCH] [-f key=value]")
    if needs_number and (not args.number or not args.number.isdigit()):
        raise ValueError(f"{args.command} {args.action} requires a numeric number")
    if args.action == "create" and args.command == "issue":
        if args.fill or not (args.title and args.body):
            raise ValueError("issue create requires --title and --body")
    elif args.action == "create" and not args.body and not args.fill:
        raise ValueError(f"{args.command} create requires --body or --fill in non-interactive mode")
    try:
        cmd = GH_COMMANDS[args.command][args.action][:]
    except KeyError:
        raise ValueError(f"{args.command} does not support '{args.action}'") from None
    if needs_number or args.action == "run":
        cmd.append(args.number)
    if args.action == "run":
        cmd += ["--ref", args.ref] if args.ref else []
        for pair in args.field:
            cmd += ["--raw-field", pair]
    if args.title:
        cmd += ["--title", args.title]
    if args.command == "pr" and args.action == "create" and args.base:
        cmd += ["--base", args.base]
    if args.body:
        cmd += ["--body", args.body]
    if args.fill:
        cmd.append("--fill")
    if args.action == "merge" and args.squash:
        cmd.append("--squash")
    print(gh(cmd, path, confirm=args.action in {"merge", "close", "run", "rerun", "cancel"}))


def plugins(args, repo, path):
    from ..plugins import plugin_files, plugin_folder, plugins_disabled
    files = plugin_files()
    if args.action == "info":
        match = next((f for f in files if f.stem == args.name), None)
        print(f"Plugin file: {match}" if match else f"Plugin not found: {args.name or '(name required)'}")
    elif not files:
        print(f"No local plugins found in {plugin_folder()}")
    else:
        for item in files:
            print(f"{item.stem}  —  {item}")
    if plugins_disabled():
        print("Plugin loading disabled by HIKARI_NO_PLUGINS=1")


HANDLERS = {
    "status": status, "scan": scan, "pull": pull, "push": push, "sync": sync_cmd,
    "force-sync": force_sync_cmd, "action-status": action_status_cmd, "release-manager": release_manager_cmd,
    "undo-redo": undo_redo_cmd, "release": release, "watch": watch, "notes": notes, "time": time_cmd,
    "diff": diff, "conflict": conflict, "repos": repos, "pr": github, "issue": github, "actions": github,
    "plugins": plugins, "about": about_cmd, "history": history,
}
