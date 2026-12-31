"""[12] ACTIONS: GitHub Actions workflows and runs, through the gh CLI."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time

from ..ui.paint import ask, say
from ..core import retry
from ..core.errors import GitError
from ..core.home import hikari_home, project_key
from ..core.repo import GitRepo
from ..tracking import set_action_outcome, success, warning
from ..ui import ask_choice, color, confirm, section, spinner
from ..ui.theme import DIM
from .base import Operation

RUN_FIELDS = "databaseId,displayTitle,workflowName,status,conclusion,headBranch,createdAt"
MARKS = {"success": "✓", "failure": "✗", "cancelled": "⊘", "skipped": "−", "": "●"}


def _json(repo: GitRepo, *args: str) -> list[dict]:
    try:
        data = json.loads(repo.run_gh(*args) or "[]")
    except FileNotFoundError:
        raise GitError("GitHub CLI 'gh' is not installed (Termux: pkg install gh).") from None
    except json.JSONDecodeError as exc:
        raise GitError("GitHub CLI returned invalid JSON.") from exc
    return data if isinstance(data, list) else []


def list_runs(repo: GitRepo, limit: int = 15) -> list[dict]:
    return _json(repo, "run", "list", "--limit", str(limit), "--json", RUN_FIELDS)


def list_workflows(repo: GitRepo) -> list[dict]:
    return _json(repo, "workflow", "list", "--json", "id,name,state,path")


def run_line(run: dict) -> str:
    mark = MARKS.get(run.get("conclusion") or "", "!")
    return (f"{mark} {run.get('workflowName', '?')} · {run.get('headBranch', '?')} · "
            f"{str(run.get('createdAt', ''))[:10]} · {run.get('displayTitle', '')}")


def artifact_dir(repo: GitRepo, run_id: str):
    return hikari_home() / "artifacts" / project_key(repo.root, 8) / run_id


def _pick(items: list, prompt: str):
    choice = ask(f"\n  {prompt} (blank = back): ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(items):
        return items[int(choice) - 1]
    if choice:
        warning("Invalid selection. No changes were made.")
    return None


def watch_run(repo: GitRepo, run_id: str) -> None:
    """Live screen (inherits the terminal); reconnects when the watch drops."""
    total = retry.max_attempts()
    for number in range(1, total + 1):
        if subprocess.run(["gh", "run", "watch", run_id], cwd=repo.root).returncode == 0 or number == total:
            return
        retry.notify("ambiguous", number, total, 3)
        time.sleep(3)


def run_menu(repo: GitRepo, run: dict) -> None:
    run_id = str(run["databaseId"])
    say(f"\n  {run_line(run)}")
    say("  [1] Summary   [2] Failed logs   [3] Watch live")
    say("  [4] Re-run    [5] Re-run failed [6] Cancel")
    say("  [7] Download artifacts   [0] Back")
    choice = ask_choice()
    if choice in {"1", "2"}:
        print(repo.run_gh("run", "view", run_id, *(("--log-failed",) if choice == "2" else ())) or "  (nothing to show)")
    elif choice == "3":
        watch_run(repo, run_id)
    elif choice in {"4", "5", "6"}:
        verb, extra = {"4": ("rerun", ()), "5": ("rerun", ("--failed",)), "6": ("cancel", ())}[choice]
        if not confirm(f"{verb.title()} run {run_id}?"):
            warning("Cancelled. No changes were made.")
            return
        repo.run_gh("run", verb, run_id, *extra)
        success(f"Sent: {verb} run {run_id}")
    elif choice == "7":
        target = artifact_dir(repo, run_id)
        target.mkdir(parents=True, exist_ok=True)
        with spinner("Downloading artifacts"):
            # A fresh folder, so files left by a dropped attempt cannot block the next one.
            with tempfile.TemporaryDirectory(dir=target.parent) as staging:
                repo.run_gh("run", "download", run_id, "--dir", staging)
                shutil.copytree(staging, target, dirs_exist_ok=True)
        success(f"Artifacts saved to {target}")


def trigger_menu(repo: GitRepo) -> None:
    workflows = list_workflows(repo)
    if not workflows:
        warning("No workflows found (.github/workflows is empty or not pushed yet).")
        return
    for index, item in enumerate(workflows, 1):
        say(f"  [{index}] {item.get('name')}  {color(item.get('path', ''), DIM)}")
    workflow = _pick(workflows, "Workflow number")
    if not workflow:
        return
    default = repo.branch()
    ref = ask(f"  Branch or tag [{default}]: ").strip() or default
    inputs: list[str] = []
    while True:
        pair = ask("  Input key=value (blank = done): ").strip()
        if not pair:
            break
        if "=" not in pair:
            warning("Use key=value.")
            continue
        inputs += ["--raw-field", pair]
    if not confirm(f"Run '{workflow.get('name')}' on {ref}?"):
        warning("Cancelled. No changes were made.")
        return
    repo.run_gh("workflow", "run", str(workflow["id"]), "--ref", ref, *inputs)
    success("Workflow started. It may take a few seconds to show in the run list. "
            "(Only workflows with 'workflow_dispatch' can be started by hand.)")


def actions_hub(repo: GitRepo) -> None:
    say("  [1] Recent runs (logs, re-run, cancel, artifacts)")
    say("  [2] Run a workflow")
    say("  [0] Back")
    choice = ask_choice()
    if choice in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to dashboard; no action performed")
    elif choice == "1":
        with spinner("Loading runs"):
            runs = list_runs(repo)
        if not runs:
            warning("No workflow runs found.")
            return
        for index, run in enumerate(runs, 1):
            say(f"  [{index}] {run_line(run)}")
        run = _pick(runs, "Run number")
        if run:
            run_menu(repo, run)
    elif choice == "2":
        trigger_menu(repo)
    else:
        warning("Unknown choice. No changes were made.")


def run(repo):
    section("GitHub Actions")
    actions_hub(repo)
    return repo


OPERATION = Operation("12", "ACTIONS", "GitHub workflows and runs", "ACTIONS", run, needs_git=True,
                      needs_remote=True, silent_summary="Actions view closed; no change requested")
