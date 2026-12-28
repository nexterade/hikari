"""Read-only summary shown on the dashboard."""
from __future__ import annotations

from .core.info import project_info
from .core.porcelain import count_changes, parse_porcelain
from .core.repo import GitRepo


def dashboard_snapshot(repo) -> dict[str, str]:
    """Build a concise dashboard summary from live project state."""
    version, _source = repo.local_version()
    info = project_info(repo)
    if not isinstance(repo, GitRepo):
        return {
            "last_update": info["last_update"], "size": info["size"],
            "version": version or "not detected",
            "files": "use SCAN FILES for inventory",
            "next_step": "Initialize Git only if you want local commit history",
        }
    dirty = repo.status_porcelain()
    entries = parse_porcelain(dirty)
    counts = count_changes(entries)
    upstream = repo.upstream()
    pair = repo.ahead_behind(upstream)
    if not upstream:
        sync = "no upstream configured"
    elif pair:
        sync = f"{pair[0]} ahead / {pair[1]} behind"
    else:
        sync = "upstream status unavailable"
    ahead, behind = pair or (0, 0)
    if dirty:
        next_step = "Review local changes before committing"
    elif behind:
        next_step = "Review incoming commits before pulling"
    elif ahead:
        next_step = "Push saved commits if ready"
    else:
        next_step = "Inspect status or scan files"
    return {
        "last_update": info["last_update"], "size": info["size"], "release": info["release"],
        "status": info["status"],
        "branch": repo.branch(),
        "working_tree": "DIRTY" if dirty else "CLEAN",
        "changes": (f"{len(entries)} path(s) · {counts['modified']} modified · {counts['added']} added · "
                    f"{counts['deleted']} deleted · {counts['untracked']} untracked"
                    + (" ·" + info["changed"].split(" ·", 1)[1] if " ·" in info["changed"] else "")),
        "remote": repo.remote() or "not configured",
        "sync": sync,
        "last_commit": repo.run("log", "-1", "--format=%h %s", check=False) or "no commits yet",
        "next_step": next_step,
    }
