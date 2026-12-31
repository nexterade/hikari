"""Read-only project facts for the dashboard: freshness, changes, size, status, latest release."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from datetime import datetime

from .fsutil import human_size, project_inventory
from .home import hikari_home, project_key
from .porcelain import parse_porcelain
from . import retry
from .repo import GitRepo

CACHE_SECONDS = 900
GH_TIMEOUT = 5


def age(timestamp: float, now: float | None = None) -> str:
    seconds = max(0, int((time.time() if now is None else now) - timestamp))
    for size, unit in ((31536000, "y"), (2592000, "mo"), (86400, "d"), (3600, "h"), (60, "m")):
        if seconds >= size:
            return f"{seconds // size}{unit} ago"
    return "just now"


def _day(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")


def _github_release(repo: GitRepo) -> dict | None:
    """Latest GitHub Release through gh, cached; None when unknown (offline, no gh, no release)."""
    if os.environ.get("HIKARI_OFFLINE") or "github.com" not in repo.remote() or not shutil.which("gh"):
        return None
    cache = hikari_home() / "cache" / f"release-{project_key(repo.root)}.json"
    try:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if time.time() - saved["at"] < CACHE_SECONDS:
            return saved["release"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    release = None
    try:
        proc = retry.run(lambda: subprocess.run(
            ["gh", "release", "view", "--json", "tagName,publishedAt"], cwd=repo.root,
            text=True, capture_output=True, timeout=GH_TIMEOUT), attempts=2)
        if proc.returncode == 0:
            release = json.loads(proc.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"at": time.time(), "release": release}), encoding="utf-8")
    except OSError:
        pass
    return release


def latest_release(repo: GitRepo) -> str:
    release = _github_release(repo)
    if release and release.get("tagName"):
        published = str(release.get("publishedAt") or "")[:10]
        return f"{release['tagName']} · GitHub" + (f" · {published}" if published else "")
    raw = repo.run("for-each-ref", "--sort=-creatordate", "--count=1",
                   "--format=%(refname:short)%09%(creatordate:unix)", "refs/tags", check=False)
    if not raw:
        return "none yet"
    tag, _, stamp = raw.partition("\t")
    return f"{tag} · local tag" + (f" · {age(int(stamp))}" if stamp.isdigit() else "")


def _state(repo: GitRepo, changed: int) -> str:
    parts = [f"DIRTY ({changed})"] if changed else []
    pair = repo.ahead_behind()
    if pair and pair[0]:
        parts.append(f"AHEAD {pair[0]}")
    if pair and pair[1]:
        parts.append(f"BEHIND {pair[1]}")
    return " · ".join(parts) or "CLEAN"


def project_info(repo, network: bool = True) -> dict[str, str]:
    """Plain strings, ready to print. Never changes the project."""
    inventory = project_inventory(repo.root)
    info = {"size": f"{human_size(int(inventory['bytes']))} · {inventory['files']} files"}
    latest = inventory["latest"]
    info["last_file"] = f"{latest[1].relative_to(repo.root)} · {age(latest[0])}" if latest else "no files"
    if not isinstance(repo, GitRepo):
        info.update(last_update=_day(latest[0]) if latest else "unknown", status="LOCAL")
        return info
    stamp = repo.run("log", "-1", "--format=%ct", check=False)
    info["last_update"] = f"{_day(int(stamp))} · {age(int(stamp))}" if stamp.isdigit() else "no commits yet"
    changed = len(parse_porcelain(repo.status_porcelain()))
    stat = repo.run("diff", "HEAD", "--shortstat", check=False)
    info["changed"] = f"{changed} path(s)" + (f" ·{stat.split(',', 1)[1]}" if "," in stat else "")
    packed = dict(line.split(": ", 1) for line in repo.run("count-objects", "-v", check=False).splitlines() if ": " in line)
    history = sum(int(packed.get(key, 0)) for key in ("size", "size-pack")) * 1024
    info["size"] += f" · .git {human_size(history)}"
    info["status"] = _state(repo, changed)
    if network:
        info["release"] = latest_release(repo)
    return info


LABELS = (("status", "Status"), ("last_update", "Last update"), ("last_file", "Last file"),
          ("changed", "Files changed"), ("size", "Project size"), ("release", "Latest release"))


def info_lines(info: dict[str, str]) -> list[str]:
    return ["PROJECT INFO", "-" * 48, *(f"  {label:<15}{info[key]}" for key, label in LABELS if key in info)]
