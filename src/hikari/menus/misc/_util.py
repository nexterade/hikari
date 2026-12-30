"""Helpers shared by the MISC utilities."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from ...ui.paint import ask, say
from ...core.constants import SKIP_DIRS
from ...ui import color
from ...ui.theme import DIM, OCEAN_BLUE


def walk_files(root: Path):
    root = Path(root).resolve()
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (Path(base) / d).is_symlink()]
        for name in names:
            p = Path(base) / name
            if not p.is_symlink():
                yield p


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024**2:
        return f"{n/1024:.1f} KB"
    if n < 1024**3:
        return f"{n/1024**2:.1f} MB"
    return f"{n/1024**3:.2f} GB"


def file_digest(path: Path, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pause() -> None:
    ask(color("\n  Press ENTER to return to Miscellaneous... ", DIM))


def header(title: str, desc: str) -> None:
    say()
    say(color("┌─ " + title.upper(), OCEAN_BLUE) + color(" ─────────────────────────────────────────", DIM))
    say(color("│ ", OCEAN_BLUE) + color(desc, DIM))
    say(color("└────────────────────────────────────────────────────────────", OCEAN_BLUE))


def validate_dirs(a: Path, b: Path) -> tuple[Path, Path]:
    a, b = a.expanduser().resolve(), b.expanduser().resolve()
    if not a.is_dir() or not b.is_dir():
        raise ValueError("Kedua path harus folder yang sudah ada.")
    if a == b or a in b.parents or b in a.parents:
        raise ValueError("Folder tidak boleh sama atau saling berada di dalam folder lain.")
    return a, b


def quote_ident(name: str) -> str:
    """Quote a SQLite identifier using SQLite's double-quote escaping rule."""
    return '"' + name.replace('"', '""') + '"'
