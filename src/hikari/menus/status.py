"""[1] STATUS: project health plus recent HIKARI actions."""
from __future__ import annotations

from ..ui.paint import say
from ..core.history import read_actions
from ..core.info import info_lines, project_info
from ..core.repo import GitRepo
from ..core.report import status_detail_text
from ..tracking import set_action_outcome
from ..ui import section, spinner
from .base import Operation

HISTORY_MARKER = "RECENT ACTIONS"


def _git_lines(repo: GitRepo) -> list[str]:
    branch = repo.branch()
    remote = repo.remote()
    lines = [f"  Branch        {branch}", f"  Remote        {remote or '(not configured)'}"]
    lines.append(f"  Working tree  {'DIRTY — changes detected' if repo.status_porcelain() else 'CLEAN'}")
    upstream = repo.run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    lines.append(f"  Upstream      {upstream or '(not configured)'}")
    if upstream:
        counts = repo.run("rev-list", "--left-right", "--count", f"HEAD...{upstream}", check=False).split()
        if len(counts) == 2 and all(item.isdigit() for item in counts):
            lines.append(f"  Ahead/behind  {counts[0]} ahead / {counts[1]} behind")
    head = repo.run("log", "-1", "--format=%h %s", check=False)
    lines.append(f"  Last commit   {head or '(no commits yet)'}")
    return lines


def recent_actions_lines(root, limit: int = 10) -> list[str]:
    lines = [HISTORY_MARKER, "-" * 48]
    records = read_actions(root)
    if not records:
        lines.append("  No HIKARI actions recorded for this project yet.")
        return lines
    for item in reversed(records[-limit:]):
        stamp = str(item.get("time", ""))
        if stamp.endswith("+00:00"):
            stamp = stamp[:-6] + "Z"
        lines.append(f"  {stamp} | {item.get('status', 'UNKNOWN'):<9} | {item.get('action', 'Action')}")
        if item.get("detail"):
            lines.append(f"      {item['detail']}")
    return lines


def action_status_text(repo) -> str:
    """Live project state and a small, privacy-conscious action history."""
    is_git = isinstance(repo, GitRepo)
    lines = ["\nACTION STATUS", "=" * 48, f"  Project       {repo.name}", f"  Path          {repo.root}",
             f"  Git mode      {'enabled' if is_git else 'local only'}"]
    version, source = repo.local_version()
    lines.append(f"  Version       {version or '(not detected)'}{f' ({source})' if source else ''}")
    if is_git:
        lines.extend(_git_lines(repo))
    else:
        lines.extend(["  Branch        (not initialized)", "  Remote        (none)",
                      "  Working tree  Local files; no Git diff available"])
    lines.append("")
    lines.extend(recent_actions_lines(repo.root))
    lines.extend(["", "Note: history stores action labels/status only, not terminal output or credentials."])
    return "\n".join(lines)


def action_status(repo) -> None:
    """Standalone ``hikari action-status`` command."""
    section("Action status")
    with spinner("Collecting live project and action state"):
        report = action_status_text(repo)
    print(report, end="")


def run(repo):
    section("Repository status")
    with spinner("Reading project health and recent actions"):
        text = repo.status_text()
        history = "\n".join(recent_actions_lines(repo.root))
        facts = "\n".join(info_lines(project_info(repo)))
        detail = status_detail_text(repo) if isinstance(repo, GitRepo) else ""
    say(text)
    say("\n" + facts)
    if detail:
        say(detail)
    say("\n" + history)
    say("\nNote: history stores action labels/status only, not terminal output or credentials.")
    set_action_outcome("SUCCESS", "Read-only project status and recent action history displayed")
    return repo


OPERATION = Operation("1", "STATUS", "Inspect project health", "STATUS", run)
