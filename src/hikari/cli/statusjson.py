"""``hikari status --json`` payload."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .._version import get_version
from ..core.info import project_info
from ..core.porcelain import count_changes, parse_porcelain
from ..core.repo import GitRepo


def status_json(repo, path: Path) -> dict:
    version, source = repo.local_version()
    result = {
        "project": repo.name, "path": str(path), "version": version, "version_source": source,
        "hikari_version": get_version(), "branch": "", "remote": "", "working_tree": "UNKNOWN",
        "changes": {"modified": 0, "added": 0, "deleted": 0, "untracked": 0},
        "sync": "no upstream", "last_commit": {"hash": "", "subject": ""},
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
    result["info"] = project_info(repo)
    if not isinstance(repo, GitRepo):
        result["working_tree"] = "LOCAL"
        return result
    result["branch"] = repo.branch()
    result["remote"] = repo.remote()
    entries = parse_porcelain(repo.status_porcelain())
    result["changes"].update(count_changes(entries))
    result["working_tree"] = "DIRTY" if entries else "CLEAN"
    upstream = repo.upstream()
    if upstream:
        pair = repo.ahead_behind(upstream)
        result["sync"] = f"{pair[0]} ahead, {pair[1]} behind" if pair else upstream
    last = repo.run("log", "-1", "--format=%h %s", check=False).split(" ", 1)
    if last and last[0]:
        result["last_commit"] = {"hash": last[0], "subject": last[1] if len(last) > 1 else ""}
    return result
