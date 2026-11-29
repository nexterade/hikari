"""Parse ``git status --porcelain=v1 -z`` output."""
from __future__ import annotations


def parse_porcelain(raw: str) -> list[tuple[str, str, str | None]]:
    """Parse Git porcelain v1 -z output into (XY, path, original_path)."""
    entries: list[tuple[str, str, str | None]] = []
    fields = raw.split("\0")
    i = 0
    while i < len(fields):
        field = fields[i]
        i += 1
        if not field:
            continue
        if len(field) < 3:
            continue
        code, path = field[:2], field[3:]
        original = None
        if code[0] in "RC" or code[1] in "RC":
            if i < len(fields) and fields[i]:
                original = fields[i]
                i += 1
        entries.append((code, path, original))
    return entries


def count_changes(entries: list[tuple[str, str, str | None]]) -> dict[str, int]:
    counts = {"modified": 0, "added": 0, "deleted": 0, "untracked": 0}
    for code, _path, _original in entries:
        if code == "??":
            counts["untracked"] += 1
        elif "D" in code:
            counts["deleted"] += 1
        elif "A" in code or "?" in code:
            counts["added"] += 1
        else:
            counts["modified"] += 1
    return counts
