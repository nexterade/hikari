"""GUI actions. Git workflows run the normal CLI, so the same safety checks apply."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .._version import get_version
from ..commands import repos
from ..core import retry
from ..core.commit_message import suggest_commit_message
from ..core.errors import GitError
from ..core.home import hikari_home
from ..core.info import project_info
from ..core.journal import track
from ..core.local import LocalProject
from ..core.porcelain import change_icon, parse_porcelain
from ..core.release import SEMVER
from ..core.repo import GitRepo
from ..core.secrets import secret_changes
from ..menus.actions import list_runs, list_workflows, run_line
from . import files

TIMEOUT = 180


def open_target(path: str):
    folder = files.absolute(path)
    try:
        return GitRepo(folder)
    except GitError:
        return LocalProject(folder)


def _git_repo(path: str) -> GitRepo:
    target = open_target(path)
    if not isinstance(target, GitRepo):
        raise ValueError("This folder is not a Git repository yet. Use INIT first.")
    return target


def execute(argv: list[str], cwd: Path) -> dict:
    env = dict(os.environ, NO_COLOR="1", GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1", PYTHONUTF8="1")
    package_root = str(Path(__file__).parents[2])  # works from a checkout, a wheel or inside the APK
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [package_root, env.get("PYTHONPATH")]))
    try:
        def call():
            return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, errors="replace", timeout=TIMEOUT)

        if argv[0] == "git":
            proc = retry.run(call, network=retry.is_git_network(argv[1:]))
        elif argv[0] == "gh":
            proc = retry.run(call, safe=retry.gh_repeatable(argv[1:]))
        else:  # HIKARI commands retry inside; custom buttons are never repeated
            proc = call()
    except FileNotFoundError:
        raise ValueError(f"Command not found: {argv[0]}") from None
    except subprocess.TimeoutExpired:
        raise ValueError(f"Stopped after {TIMEOUT}s: {' '.join(argv[:3])}") from None
    return {"ok": proc.returncode == 0, "output": (proc.stdout + proc.stderr).strip()[-60000:]}


def state(path: str) -> dict:
    target = open_target(path)
    is_git = isinstance(target, GitRepo)
    version, _ = target.local_version()
    result = {"path": str(target.root), "name": target.name, "git": is_git, "version": version,
              "info": project_info(target), "changes": [], "branch": "", "remote": "",
              "hikari": get_version(), "projects": [r["path"] for r in repos.load()["repos"]]}
    if is_git:
        result["branch"] = target.branch()
        result["remote"] = target.remote()
        result["changes"] = [{"icon": change_icon(code), "path": item}
                             for code, item, _ in parse_porcelain(target.status_porcelain())][:200]
    return result


def command(path: str, name: str, value: str = "") -> dict:
    """One button = one command. ``value`` is the only user text and never reaches a shell."""
    target = open_target(path)
    cwd = target.root
    hikari = [sys.executable, "-m", "hikari", "--path", str(cwd)]
    if name == "init":
        if isinstance(target, GitRepo):
            raise ValueError("Already a Git repository.")
        target.init_repo()
        return {"ok": True, "output": "Initialized an empty local Git repository."}
    if name in {"status", "scan"}:
        return execute([*hikari, name], cwd)
    repo = _git_repo(path)
    plain = {"pull": [*hikari, "pull"], "sync": [*hikari, "sync", "--yes"],
             "force-sync": [*hikari, "force-sync", "--yes"],
             "diff": ["git", "diff", "HEAD"], "log": ["git", "log", "-20", "--date=short", "--pretty=%h %ad %s"],
             "branches": ["git", "branch", "-a", "-vv"], "fetch": ["git", "fetch", "--prune", "origin"],
             "tags": ["git", "tag", "--sort=-creatordate"], "releases": ["gh", "release", "list"]}
    if name in plain:
        return execute(plain[name], cwd)
    if name == "push":
        if repo.status_porcelain():
            note = "Note: uncommitted changes stay local. Use COMMIT or SYNC to include them.\n"
        else:
            note = ""
        with track(repo, "PUSH (GUI)"):
            repo.push()
        return {"ok": True, "output": note + "Pushed."}
    if name == "commit":
        if not repo.status_porcelain():
            raise ValueError("Nothing to commit.")
        risky = secret_changes(repo)
        if risky:
            raise ValueError("Secret-like files, add them to .gitignore first: " + ", ".join(risky[:8]))
        message = value.strip() or suggest_commit_message(repo).full
        with track(repo, "COMMIT (GUI)"):
            repo.add_all()
            repo.commit(message)
        return {"ok": True, "output": "Committed: " + message.splitlines()[0]}
    if name in {"switch", "release"} and (not value or value.startswith("-")):
        raise ValueError("A value is required.")
    if name == "switch":
        return execute(["git", "switch", value], cwd)
    if name == "release":
        if not SEMVER.fullmatch(value):
            raise ValueError("Version must look like v1.2.3")
        return execute([*hikari, "release", "--version", value, "--yes"], cwd)
    if name in {"run-rerun", "run-cancel", "run-log"}:
        if not value.isdigit():
            raise ValueError("Invalid run id.")
        argv = {"run-rerun": ["gh", "run", "rerun", value], "run-cancel": ["gh", "run", "cancel", value],
                "run-log": ["gh", "run", "view", value, "--log-failed"]}[name]
        return execute(argv, cwd)
    if name == "workflow-run":
        if not value.isdigit():
            raise ValueError("Invalid workflow id.")
        return execute(["gh", "workflow", "run", value, "--ref", repo.require_branch()], cwd)
    raise ValueError("Unknown command.")


def actions(path: str) -> dict:
    repo = _git_repo(path)
    runs = [{"id": r.get("databaseId"), "line": run_line(r)} for r in list_runs(repo)]
    return {"runs": runs, "workflows": list_workflows(repo)}


def _buttons_file() -> Path:
    return hikari_home() / "buttons.json"


def buttons() -> list[dict]:
    try:
        data = json.loads(_buttons_file().read_text(encoding="utf-8"))
        return [b for b in data if isinstance(b, dict) and b.get("label") and b.get("cmd")]
    except (OSError, ValueError, TypeError):
        return []


def save_button(label: str, cmd: str) -> list[dict]:
    """Add or replace a custom button; an empty command removes it."""
    label = label.strip()[:30]
    if not label:
        raise ValueError("Button needs a name.")
    items = [b for b in buttons() if b["label"] != label]
    if cmd.strip():
        items.append({"label": label, "cmd": cmd.strip()})
    _buttons_file().parent.mkdir(parents=True, exist_ok=True)
    _buttons_file().write_text(json.dumps(items, indent=2), encoding="utf-8")
    return items


def run_button(path: str, label: str) -> dict:
    """Run a saved button. Only commands the user saved can be run, inside the project folder."""
    match = next((b for b in buttons() if b["label"] == label), None)
    if not match:
        raise ValueError("Unknown button.")
    return execute(["sh", "-c", match["cmd"]], open_target(path).root)


def add_project(path: str) -> list[str]:
    repos.add(files.absolute(path))
    return [r["path"] for r in repos.load()["repos"]]


def remove_project(path: str) -> list[str]:
    repos.remove(path)
    return [r["path"] for r in repos.load()["repos"]]
