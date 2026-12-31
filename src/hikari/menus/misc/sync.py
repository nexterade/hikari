"""[5] SYNC HELPER (two-folder diff/sync) and [6] SYNC REMOTE (rclone)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ...core import retry
from ...ui.paint import ask, say
from ...tracking import error, success, warning
from ...ui import spinner
from ._util import file_digest, header, validate_dirs, walk_files


def sync_helper(root: Path) -> None:
    header("Sync Helper", "Hash-based diff + safe two-folder sync")
    other = Path(ask("  Other folder: ").strip()).expanduser().resolve()
    try:
        source, dest = validate_dirs(root, other)
    except ValueError as exc:
        error(str(exc)); return
    diff = {"new": [], "changed": [], "same": []}
    with spinner("Comparing file hashes"):
        for p in walk_files(source):
            rel = p.relative_to(source); q = dest / rel
            if not q.exists(): diff["new"].append(rel)
            elif q.is_file() and file_digest(p) == file_digest(q): diff["same"].append(rel)
            else: diff["changed"].append(rel)
    say(f"\n  SOURCE   {source}")
    say(f"  DEST     {dest}")
    say(f"  NEW      {len(diff['new'])}")
    say(f"  CHANGED  {len(diff['changed'])}")
    say(f"  SAME     {len(diff['same'])}")
    if not (diff["new"] or diff["changed"]):
        success("Folders are synchronized."); return
    if ask("\n  Copy source → destination? [y/N]: ").strip().lower() not in {"y", "yes"}:
        warning("Sync cancelled."); return
    count = 0
    with spinner("Copying files"):
        for p in walk_files(source):
            q = dest / p.relative_to(source)
            if q.exists() and p.relative_to(source) not in diff["changed"] and q.is_file():
                continue
            q.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, q); count += 1
    success(f"Synced {count} file(s).")


def sync_remote(root: Path) -> None:
    header("Sync Remote", "Sync local project with an rclone remote")
    if not shutil.which("rclone"):
        error("rclone tidak ditemukan di PATH.")
        return
    remote = ask("  rclone destination (example: gdrive:Projects/HIKARI): ").strip()
    if not remote or remote.startswith("-"):
        warning("Remote tidak valid."); return
    direction = ask("  Direction [upload/download] (default upload): ").strip().lower() or "upload"
    if direction not in {"upload", "download"}:
        warning("Direction harus upload atau download."); return
    if direction == "upload":
        cmd = ["rclone", "copy", str(root), remote]
    else:
        cmd = ["rclone", "copy", remote, str(root)]
    if ask(f"\n  Run: {' '.join(cmd)} [y/N]: ").strip().lower() not in {"y", "yes"}:
        warning("Remote sync cancelled."); return
    with spinner("Running rclone sync"):
        proc = retry.run(lambda: subprocess.run(cmd, text=True, capture_output=True), temporary_codes=(5,))
    if proc.returncode:
        error(proc.stderr.strip() or "rclone failed")
        return
    success("Remote sync completed.")
    if proc.stdout.strip(): print(proc.stdout.strip())
