"""HIKARI's activity report: what it did, with before/after, kept as JSON and Markdown.

The JSON file is the source of truth. Each new entry is merged into the existing history and the
Markdown file is rebuilt from it. Reports live outside the target repository.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path

from .history import read_actions
from .home import hikari_home, project_key
from .porcelain import parse_porcelain
from .report import safe_url
from .repo import GitRepo

MAX_ENTRIES = 1000
_notes: ContextVar[list | None] = ContextVar("hikari_journal_notes", default=None)


def _config() -> Path:
    return hikari_home() / "config.json"


def report_dir() -> Path:
    """``$HIKARI_REPORT_DIR``, else the saved folder, else ``~/.hikari/reports/history``."""
    if os.environ.get("HIKARI_REPORT_DIR"):
        return Path(os.environ["HIKARI_REPORT_DIR"]).expanduser()
    try:
        saved = json.loads(_config().read_text(encoding="utf-8")).get("report_dir")
    except (OSError, ValueError, AttributeError):
        saved = None
    return Path(saved).expanduser() if saved else hikari_home() / "reports" / "history"


def set_report_dir(folder: str) -> Path:
    path = Path(folder).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    _config().parent.mkdir(parents=True, exist_ok=True)
    _config().write_text(json.dumps({"report_dir": str(path)}, indent=2), encoding="utf-8")
    return path


def report_paths(root) -> tuple[Path, Path]:
    name = re.sub(r"[^\w.-]+", "-", Path(root).name) or "project"
    stem = f"hikari-history-{name}-{project_key(root, 6)}"
    return report_dir() / f"{stem}.json", report_dir() / f"{stem}.md"


def snapshot(repo) -> dict:
    """The facts compared before and after an action. Read-only and never raises."""
    try:
        version = repo.local_version()[0]
        if not isinstance(repo, GitRepo):
            return {"mode": "local", "version": version or ""}
        changes = parse_porcelain(repo.run("status", "--porcelain=v1", "-z", "-uall", check=False, strip=False))
        upstream = repo.upstream()
        pair = repo.ahead_behind(upstream) if upstream else None
        return {
            "mode": "git", "version": version or "", "branch": repo.run("branch", "--show-current", check=False),
            "commit": repo.run("log", "-1", "--format=%h %s", check=False), "remote": safe_url(repo.remote()),
            "sync": f"{pair[0]} ahead / {pair[1]} behind" if pair else "",
            "latest tag": repo.latest_tag() or "",
            "changed files": [f"{code.strip()} {path}" for code, path, _ in changes],
        }
    except Exception:  # a report must never break the action it describes
        return {}


def note(label: str, before, after) -> None:
    """Add an extra before/after fact to the running entry (for example GitHub topics)."""
    notes = _notes.get()
    if notes is not None:
        notes.append({"field": label, "before": before, "after": after})


def read_entries(root) -> list[dict]:
    path = report_paths(root)[0]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return list(data["entries"])
    except FileNotFoundError:
        # First report: carry over the older short action history.
        return [{"time": item.get("time", ""), "action": item.get("action", ""), "status": item.get("status", ""),
                 "detail": item.get("detail", ""), "changes": []}
                for item in read_actions(root) if item.get("status") != "STARTED"]
    except (ValueError, KeyError, TypeError):
        # Keep a damaged file aside instead of overwriting it.
        path.replace(path.with_name(f"{path.name}.damaged-{int(time.time())}"))
        return []


def _cell(value) -> str:
    if isinstance(value, list):
        items = [str(item) for item in value]
        value = ", ".join(items[:20]) + (f" … +{len(items) - 20} more" if len(items) > 20 else "")
    return re.sub(r"\s+", " ", str(value)).replace("|", "\\|") or "—"


def markdown(root, entries: list[dict]) -> str:
    out = [f"# HIKARI History — {Path(root).name}", "", f"- Project: `{root}`", f"- Actions: {len(entries)}",
           f"- Updated: {datetime.now().astimezone().isoformat(timespec='seconds')}", "", "Newest first."]
    for entry in reversed(entries):
        out += ["", "---", "", f"## {entry.get('time', '')} · {entry.get('action', '')} · {entry.get('status', '')}", ""]
        if entry.get("detail"):
            out.append(f"- Result: {_cell(entry['detail'])}")
        if "seconds" in entry:
            out.append(f"- Duration: {entry['seconds']}s")
        if entry.get("changes"):
            out += ["", "| What | Before | After |", "|---|---|---|"]
            out += [f"| {_cell(c['field'])} | {_cell(c['before'])} | {_cell(c['after'])} |" for c in entry["changes"]]
        elif "seconds" in entry:
            out.append("- Changes: none")
    return "\n".join(out) + "\n"


def _write(path: Path, text: str) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def append(root, entry: dict) -> None:
    try:
        json_path, md_path = report_paths(root)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        entries = [*read_entries(root), entry][-MAX_ENTRIES:]
        _write(json_path, json.dumps({"project": str(root), "entries": entries}, indent=2, ensure_ascii=False) + "\n")
        _write(md_path, markdown(root, entries))
    except OSError as exc:
        print(f"  (history report not saved: {exc.strerror or exc})", file=sys.stderr)


@contextmanager
def track(repo, action: str):
    """Record one action. Set ``result['status']`` / ``result['detail']`` / ``result['repo']`` inside."""
    before, started = snapshot(repo), time.monotonic()
    result = {"status": "SUCCESS", "detail": "", "repo": repo}
    notes: list = []
    token = _notes.set(notes)
    try:
        yield result
    except (KeyboardInterrupt, EOFError):
        result.update(status="CANCELLED", detail="Interrupted by user")
        raise
    except BaseException as exc:
        result.update(status="FAILED", detail=str(exc)[:300])
        raise
    finally:
        _notes.reset(token)
        after = snapshot(result["repo"])
        changes = [{"field": key, "before": before.get(key, ""), "after": after.get(key, "")}
                   for key in dict.fromkeys([*before, *after]) if before.get(key, "") != after.get(key, "")]
        append(repo.root, {
            "time": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), "action": action,
            "status": result["status"], "detail": result["detail"],
            "seconds": round(time.monotonic() - started, 1), "changes": changes + notes,
        })
