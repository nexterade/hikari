"""Read-only filesystem inventory helpers."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from .constants import SKIP_DIRS


def iter_project_files(root: Path):
    """Yield non-symlink project files while pruning known heavy/metadata dirs."""
    root = Path(root)
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for filename in sorted(filenames):
            path = Path(current) / filename
            if not path.is_symlink():
                yield path


def project_inventory(root: Path) -> dict[str, object]:
    """Collect safe, local-only inventory metadata for human-readable reports."""
    ignored = SKIP_DIRS
    files: list[Path] = []
    dirs = 0
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored and not (Path(current) / d).is_symlink())
        dirs += len(dirnames)
        folder = Path(current)
        files.extend(folder / name for name in filenames if name not in {".DS_Store"})
    total_bytes = 0
    file_count = 0
    latest: tuple[float, Path] | None = None
    extensions: dict[str, int] = {}
    for path in files:
        if path.is_symlink():
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        file_count += 1
        total_bytes += stat.st_size
        if latest is None or stat.st_mtime > latest[0]:
            latest = (stat.st_mtime, path)
        ext = path.suffix.lower() or "[no extension]"
        extensions[ext] = extensions.get(ext, 0) + 1
    return {"files": file_count, "dirs": dirs, "bytes": total_bytes,
            "latest": latest, "extensions": extensions}


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


def inventory_lines(root: Path) -> list[str]:
    info = project_inventory(root)
    lines = [f"  Location      {root}", f"  Scanned at    {datetime.now().astimezone().isoformat(timespec='seconds')}",
             f"  Directories   {info['dirs']}", f"  Files         {info['files']}", f"  Total size    {human_size(int(info['bytes']))}"]
    latest = info["latest"]
    if latest:
        stamp, path = latest
        lines.append(f"  Latest file   {path.relative_to(root)}")
        lines.append(f"  Modified at   {datetime.fromtimestamp(stamp).astimezone().isoformat(timespec='seconds')}")
    else:
        lines.append("  Latest file   (no files found)")
    return lines
