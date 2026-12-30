"""HISTORY / LOG: commits, tags and branch divergence."""
from __future__ import annotations

from ...ui.paint import say
from ...core.repo import GitRepo
from ...ui import section


def history_log(repo: GitRepo) -> None:
    """Display readable local history and, when available, remote divergence."""
    section("Git history & log")
    branch = repo.branch()
    say(f"Project: {repo.name} | Branch: {branch} | Path: {repo.root}")
    say("Recent commits (newest first):")
    commits = repo.run("log", "-15", "--date=short", "--pretty=format:%h | %ad | %an | %s", check=False)
    say(commits or "  No commits yet.")
    tags = repo.run("tag", "--sort=-creatordate", "--format=%(refname:short) | %(creatordate:short) | %(subject)", check=False)
    say("\nRecent tags:")
    say("\n".join(tags.splitlines()[:10]) if tags else "  No tags found.")
    upstream = repo.run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    if upstream:
        counts = repo.run("rev-list", "--left-right", "--count", f"HEAD...{upstream}", check=False)
        say(f"\nUpstream: {upstream}")
        if counts:
            ahead, behind = counts.split()[:2]
            say(f"Local-only commits: {ahead} | Remote-only commits: {behind}")
            if int(ahead) and int(behind):
                say("Interpretation: branches diverged; inspect the log before pulling/pushing.")
    else:
        say("\nUpstream: not configured for this branch.")
    say("\nTip: commit = saved local snapshot; push = publish commits; pull = integrate remote commits.")
