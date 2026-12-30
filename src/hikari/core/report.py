"""Detailed, read-only facts for the PUSH and STATUS reports."""
from __future__ import annotations

import re

from .porcelain import change_icon, parse_porcelain
from .repo import GitRepo

_LIMIT = 15
_LOG = "--format=%h%x09%an%x09%ar%x09%s"


def safe_url(url: str) -> str:
    """Hide credentials embedded in a remote URL."""
    return re.sub(r"(://)[^/@]+@", r"\1", url)


def _commits(repo: GitRepo, span: str, limit: int) -> list[str]:
    raw = repo.run("log", span, f"--max-count={limit}", _LOG, check=False)
    rows = []
    for line in raw.splitlines():
        short, author, when, subject = (line.split("\t", 3) + ["", "", ""])[:4]
        rows.append(f"  • {short} {subject}  ({author}, {when})")
    return rows


def push_plan(repo: GitRepo) -> dict:
    """What a push would publish right now."""
    ref = repo.tracking_ref()
    span = f"{ref}..HEAD" if ref else "HEAD"
    count = repo.run("rev-list", "--count", span, check=False)
    return {
        "branch": repo.branch(), "remote": safe_url(repo.remote()), "span": span,
        "count": int(count) if count.isdigit() else 0,
        "commits": _commits(repo, span, _LIMIT),
        "stat": repo.run("diff", "--shortstat", ref, "HEAD", check=False).strip() if ref else "",
        "files": repo.run("diff", "--name-status", ref, "HEAD", check=False).splitlines() if ref else [],
        "old": repo.run("rev-parse", "--short", ref, check=False) if ref else "",
        "new": repo.run("rev-parse", "--short", "HEAD", check=False),
    }


def push_plan_text(plan: dict) -> str:
    out = ["", "PUSH PLAN", "=" * 48, f"  Branch        {plan['branch']} → origin/{plan['branch']}",
           f"  Remote        {plan['remote']}", f"  To publish    {plan['count']} commit(s)"]
    out += plan["commits"]
    if plan["count"] > len(plan["commits"]):
        out.append(f"  … and {plan['count'] - len(plan['commits'])} more")
    if plan["stat"]:
        out.append(f"  Changes       {plan['stat']}")
    for line in plan["files"][:_LIMIT]:
        code, _, path = line.partition("\t")
        out.append(f"    {code[:1]}  {path.replace(chr(9), ' → ')}")
    if len(plan["files"]) > _LIMIT:
        out.append(f"    … and {len(plan['files']) - _LIMIT} more file(s)")
    return "\n".join(out)


def push_result_text(plan: dict, seconds: float) -> str:
    out = ["", "PUSH REPORT", "=" * 48, f"  Published     {plan['count']} commit(s)",
           f"  Range         {plan['old'] or '(new branch)'} → {plan['new']}",
           f"  Duration      {seconds:.1f}s"]
    match = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", plan["remote"])
    if match and plan["old"] and plan["count"]:
        out.append(f"  Compare       https://github.com/{match.group(1)}/compare/{plan['old']}...{plan['new']}")
    return "\n".join(out)


def status_detail_text(repo: GitRepo) -> str:
    """Recent commits, per-file line counts, stashes and the latest tag."""
    out = ["", "RECENT COMMITS", "=" * 48]
    out += _commits(repo, "HEAD", 5) or ["  (no commits yet)"]
    numbers = {}
    for line in repo.run("diff", "HEAD", "--numstat", check=False).splitlines():
        added, removed, path = (line.split("\t", 2) + ["", ""])[:3]
        numbers[path] = f"+{added} -{removed}" if added.isdigit() else "(binary)"
    entries = parse_porcelain(repo.status_porcelain())
    out += ["", "CHANGED FILES", "=" * 48]
    for code, path, _original in entries[:_LIMIT]:
        out.append(f"  {change_icon(code)} {path}  {numbers.get(path, '(untracked)' if '?' in code else '')}".rstrip())
    if len(entries) > _LIMIT:
        out.append(f"  … and {len(entries) - _LIMIT} more")
    if not entries:
        out.append("  ✓ Nothing changed since the last commit.")
    stashes = repo.run("stash", "list", check=False).splitlines()
    out += ["", f"  Stashes       {len(stashes)}", f"  Latest tag    {repo.latest_tag() or '(none)'}"]
    return "\n".join(out)
