"""[2] GHOST GREP: smart project-wide pattern search."""
from __future__ import annotations

import re
from pathlib import Path

from ...tracking import error, success, warning
from ...ui import spinner
from ._util import header, walk_files


def ghost_grep(root: Path) -> None:
    header("Ghost Grep", "Smart project-wide pattern search")
    pattern = input("  Pattern: ").strip()
    if not pattern:
        warning("Pattern kosong.")
        return
    regex = input("  Regex mode? [y/N]: ").strip().lower() in {"y", "yes"}
    try:
        rx = re.compile(pattern if regex else re.escape(pattern), re.I)
    except re.error as exc:
        error(f"Invalid regex: {exc}")
        return
    limit_raw = input("  Max results [300]: ").strip()
    try:
        limit = max(1, int(limit_raw or "300"))
    except ValueError:
        limit = 300
    found = 0
    with spinner("Searching project files"):
        for p in walk_files(root):
            try:
                with p.open("r", encoding="utf-8") as f:
                    for line_no, line in enumerate(f, 1):
                        if rx.search(line):
                            print(f"  {p.relative_to(root)}:{line_no}: {line.rstrip()[:280]}")
                            found += 1
                            if found >= limit:
                                break
            except (OSError, UnicodeDecodeError):
                continue
            if found >= limit:
                break
    success(f"Found {found} match(es).")
