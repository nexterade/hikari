"""Discover changelog/history files inside a project."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .constants import SKIP_DIRS


def find_changelogs(root: Path) -> list[Path]:
    """Discover changelog/history files by exact basename patterns, pruning skipped dirs."""
    extensions = {".md", ".mdx", ".rst", ".txt", ".adoc", ".asciidoc"}
    pattern = re.compile(r"^(?:changelog|change-log|changes|history|release-notes?|version-history|whatsnew|news)(?:[-_.]v?\d+(?:\.\d+){0,2})?$", re.I)
    found: list[Path] = []
    root = Path(root)
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for filename in sorted(filenames):
            path = Path(current) / filename
            if path.suffix.lower() not in extensions or path.is_symlink():
                continue
            stem = path.stem.replace(" ", "-").replace("_", "-")
            if pattern.fullmatch(stem):
                found.append(path)

    def rank(path: Path):
        name = path.stem.lower().replace("_", "-").replace(" ", "-")
        return (0 if name.startswith("changelog") or name.startswith("change-log") else 1 if name.startswith("release-note") else 2 if name.startswith(("history", "changes")) else 3, name, path.relative_to(root).as_posix().lower())
    return sorted(found, key=rank)
