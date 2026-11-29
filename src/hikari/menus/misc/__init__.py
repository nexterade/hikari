"""[12] MISC: local utilities (tree, grep, hashing, backups, folder sync, exports)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ...tracking import error, warning
from ...ui import ask_choice, color
from ...ui.theme import BOLD, DIM, GRAY_VALUE, OCEAN_BLUE, PROMPT
from ..base import Operation
from ._util import header, pause
from .backup import backup_rotator
from .colornote import color_note_exporter
from .grep import ghost_grep
from .hasher import file_hasher
from .sync import sync_helper, sync_remote
from .tree import tree_printer

# key -> (icon, name, description, function)
TOOLS = {
    "1": ("🌳", "TREE PRINTER", "dependency tree + orphan audit", tree_printer),
    "2": ("👁", "GHOST GREP", "smart project-wide search", ghost_grep),
    "3": ("🔐", "FILE HASHER", "SHA-256 + integrity verification", file_hasher),
    "4": ("💾", "BACKUP ROTATOR", "ZIP backup + retention rotation", backup_rotator),
    "5": ("🔄", "SYNC HELPER", "hash-based two-folder diff/sync", sync_helper),
    "6": ("🌐", "SYNC REMOTE", "rclone remote copy", sync_remote),
    "7": ("📝", "COLORNOTE EXPORTER", "SQLite notes → Markdown + HTML", color_note_exporter),
}


def miscellaneous(root: Path) -> None:
    """Native HIKARI hybrid of the useful Semut/YookAI file utilities."""
    while True:
        header("Miscellaneous", "HIKARI utility lab — project files, folders & integrity")
        print(color("  TARGET", OCEAN_BLUE) + f"  {root}")
        for key, (icon, name, desc, _) in TOOLS.items():
            print(f"  {color('['+key+']', PROMPT)} {icon}  {color(name, BOLD + GRAY_VALUE):<22} {color(desc, DIM)}")
        print(f"  {color('[Q]', OCEAN_BLUE)}  Back to Git/GitHub console")
        choice = ask_choice().lower()
        if choice == "q":
            return
        item = TOOLS.get(choice)
        if not item:
            warning("Unknown utility. Choose 1-7 or Q.")
            pause()
            continue
        try:
            item[3](root)
        except (OSError, ValueError, sqlite3.DatabaseError) as exc:
            error(str(exc))
        pause()


def run(repo):
    miscellaneous(repo.root)
    return repo


OPERATION = Operation("12", "MISC", "Local utilities", "MISCELLANEOUS", run,
                      silent_summary="Utility menu returned; no terminal result was reported")
