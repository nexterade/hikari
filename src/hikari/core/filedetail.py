"""One changed file in detail: state, size, line counts and diff. Read-only."""
from __future__ import annotations

import re
from datetime import datetime

from .fsutil import human_size
from .porcelain import parse_porcelain
from .repo import GitRepo
from .secrets import has_secret_content, is_secret_name

GROUPS = (("added", "Added"), ("modified", "Changed"), ("deleted", "Deleted"), ("untracked", "Untracked"))
MAX_LINES = 200
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _kind(code: str) -> str:
    if code == "??":
        return "untracked"
    if "D" in code:
        return "deleted"
    return "added" if "A" in code else "modified"


def changed_files(repo: GitRepo) -> list[dict]:
    """Numbered in display order: added, changed, deleted, untracked."""
    raw = repo.run("status", "--porcelain=v1", "-z", "-uall", check=False, strip=False)
    items = [{"kind": _kind(code), "path": path, "original": original}
             for code, path, original in parse_porcelain(raw)]
    order = [key for key, _ in GROUPS]
    return sorted(items, key=lambda item: (order.index(item["kind"]), item["path"]))


def file_detail(repo: GitRepo, item: dict) -> tuple[list[tuple[str, str]], list[str], bool]:
    """(facts, body lines, body_is_diff). Secret-like files never show their content."""
    path, target = item["path"], repo.root / item["path"]
    facts = [("File", path), ("State", dict(GROUPS)[item["kind"]])]
    if item["original"]:
        facts.append(("Renamed from", item["original"]))
    exists = target.is_file() and not target.is_symlink()
    if exists:
        info = target.stat()
        facts += [("Size", human_size(info.st_size)),
                  ("Modified at", datetime.fromtimestamp(info.st_mtime).strftime("%Y-%m-%d %H:%M"))]
    secret = is_secret_name(path) or (exists and has_secret_content(target))
    spec = [f":(literal){name}" for name in (item["original"], path) if name]
    has_head = bool(repo.run("rev-parse", "--verify", "-q", "HEAD", check=False))
    diff = ""
    if item["kind"] != "untracked" and has_head:
        counts = repo.run("diff", "HEAD", "--numstat", "-M", "--", *spec, check=False).split("\t")
        if len(counts) >= 2 and counts[0].isdigit():
            facts.append(("Lines", f"+{counts[0]} -{counts[1]}"))
        if not secret:
            diff = repo.run("diff", "HEAD", "-M", "--no-color", "--no-ext-diff", "--", *spec, check=False)
    if secret:
        return facts, ["(content hidden: this looks like a secret file)"], False
    if diff:
        body, is_diff = diff.splitlines(), True
    elif exists:
        data = target.read_bytes()[:256_000]
        if b"\0" in data:
            return facts, ["(binary file)"], False
        body, is_diff = data.decode("utf-8", "replace").splitlines(), False
        facts.append(("Lines", str(len(body))))
    else:
        return facts, ["(no content to show)"], False
    body = [_CONTROL.sub(" ", line)[:300] for line in body]
    if len(body) > MAX_LINES:
        body = body[:MAX_LINES] + [f"… {len(body) - MAX_LINES} more line(s)"]
    return facts, body, is_diff
