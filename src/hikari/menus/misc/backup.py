"""[4] BACKUP ROTATOR: ZIP backup with retention rotation."""
from __future__ import annotations

import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from ...ui.paint import ask, say
from ...core.home import hikari_home, project_key
from ...tracking import error, success, warning
from ...ui import spinner
from ._util import fmt_size, header, walk_files


def _archives(folder: Path, name: str, key: str, legacy: bool = False) -> list[Path]:
    """This project's backups, newest first. Older un-keyed names are restorable, never rotated."""
    if not folder.is_dir():
        return []
    keys = f"(?:{key}-)?" if legacy else f"{key}-"
    pattern = re.compile(re.escape(name) + "-" + keys + r"\d{8}-\d{6}\.zip")
    found = [p for p in folder.iterdir() if pattern.fullmatch(p.name)]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def backup_rotator(root: Path) -> None:
    """Create rotated ZIP backups or safely restore a selected backup."""
    header("Backup Rotator", "ZIP backup, retention rotation + restore")
    default_dir = hikari_home() / "backups"
    say("  [1] CREATE BACKUP")
    say("  [2] RESTORE BACKUP")
    say("  [Q] Cancel")
    action = ask("  Choose action: ").strip().lower()
    if action == "q" or not action:
        warning("Backup operation cancelled.")
        return
    raw = ask(f"  Backup directory [{default_dir}]: ").strip()
    backup_dir = Path(raw).expanduser().resolve() if raw else default_dir

    key = project_key(root.resolve(), 8)
    if action == "2":
        archives = _archives(backup_dir, root.name, key, legacy=True)
        if not archives:
            warning(f"No {root.name}-*.zip backups found in {backup_dir}")
            return
        say("\n  AVAILABLE BACKUPS (newest first)")
        for i, archive in enumerate(archives, 1):
            say(f"  [{i}] {archive.name}  ({fmt_size(archive.stat().st_size)})")
        selected = ask("  Backup number [1, newest] (blank cancels): ").strip()
        if not selected:
            warning("Restore cancelled.")
            return
        try:
            archive = archives[int(selected) - 1]
        except (ValueError, IndexError):
            warning("Invalid backup selection; nothing restored.")
            return
        destination_raw = ask(f"  Restore destination [{root}]: ").strip()
        destination = Path(destination_raw).expanduser().resolve() if destination_raw else root.resolve()
        if not destination.is_dir():
            warning("Restore destination must be an existing directory; nothing restored.")
            return
        # Validate all members before writing: reject absolute paths and traversal.
        with zipfile.ZipFile(archive, "r") as z:
            members = z.infolist()
            unsafe = []
            for member in members:
                name = Path(member.filename)
                if name.is_absolute() or ".." in name.parts or not member.filename:
                    unsafe.append(member.filename)
            if unsafe:
                error("Backup contains unsafe paths; restore refused.")
                return
            files = [m for m in members if not m.is_dir()]
            existing = [destination / Path(m.filename) for m in files if (destination / Path(m.filename)).exists()]
            say(f"\n  BACKUP   {archive}")
            say(f"  DEST     {destination}")
            say(f"  FILES    {len(files)}")
            say(f"  OVERWRITE {len(existing)} existing file(s)")
            warning("Restore can overwrite files at the destination.")
            confirm_text = ask("  Restore backup? [y/N] ").strip().lower()
            if confirm_text not in {"y", "yes"}:
                warning("Restore cancelled; no files changed.")
                return
            for member in files:
                target = (destination / Path(member.filename)).resolve()
                if target != destination and destination not in target.parents:
                    error("Archive path escaped destination; restore refused.")
                    return
            with spinner("Restoring files"):
                for member in files:
                    target = destination / Path(member.filename)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member, "r") as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)
        success(f"Restored {len(files)} file(s) from {archive.name} to {destination}")
        return

    if action != "1":
        warning("Unknown action; nothing changed.")
        return
    try:
        keep = max(1, int(ask("  Keep newest backups [5]: ").strip() or "5"))
    except ValueError:
        keep = 5
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{root.name}-{key}-{stamp}.zip"
    with spinner("Creating project backup"):
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for p in walk_files(root):
                if backup_dir.resolve() in p.parents:
                    continue  # never pack older backups into the new one
                z.write(p, p.relative_to(root))
    archives = _archives(backup_dir, root.name, key)
    for old in archives[keep:]:
        old.unlink(missing_ok=True)
    success(f"Backup created: {target}")
    say(f"  Rotation: keeping {min(keep, len(archives))} backup(s).")
