"""[13] MISC: local utilities (tree, grep, hashing, backups, folder sync, rclone, SSH manager)."""
from __future__ import annotations

from pathlib import Path

from ...ui.paint import say
from ...tracking import error, warning
from ...ui import ask_choice, color
from ...ui.term import color_enabled, panel_width
from ...ui.theme import BOLD, DIM, OCEAN_BLUE, PROMPT, VALUE_WHITE
from ..base import Operation
from ._util import header, pause
from .backup import backup_rotator
from .grep import ghost_grep
from .hasher import file_hasher
from .ssh import ssh_manager
from .sync import sync_helper, sync_remote
from .tree import tree_printer

# key -> (icon, name, description, function)
TOOLS = {
    "1": ("🍏", "TREE PRINTER", "dependency tree + orphan audit", tree_printer),
    "2": ("👀", "GHOST GREP", "smart project-wide search", ghost_grep),
    "3": ("🗳️", "FILE HASHER", "SHA-256 + integrity verification", file_hasher),
    "4": ("🗂️", "BACKUP ROTATOR", "ZIP backup + retention rotation", backup_rotator),
    "5": ("🪃", "SYNC HELPER", "hash-based two-folder diff/sync", sync_helper),
    "6": ("🌠", "SYNC REMOTE", "rclone remote copy", sync_remote),
    "7": ("🌊", "HIKARI ./SSH", "SSH manager for OpenWrt/VPS (Termux)", ssh_manager),
}


_NAME_COLUMN = 10  # 1-based screen column where every tool name starts


def _print_tools() -> None:
    width = max(len(item[1]) for item in TOOLS.values())
    narrow = panel_width() < 64
    for key, (icon, name, desc, _) in TOOLS.items():
        # Emoji widths differ between terminals, so jump to a fixed column instead of counting.
        gap = f"\033[{_NAME_COLUMN}G" if color_enabled() else " "
        row = f"  {color('[' + key + ']', PROMPT)} {icon}{gap}{color(name.ljust(width), BOLD + VALUE_WHITE)}"
        detail = f"{color('>>', OCEAN_BLUE)} {color(desc, DIM)}"
        if narrow:
            say(f"{row}\n{' ' * (_NAME_COLUMN - 1)}{detail}")
        else:
            say(f"{row}  {detail}")
    say(f"  {color('[Q]', OCEAN_BLUE)}  {color('Back to Git/GitHub console', BOLD + VALUE_WHITE)}")


def miscellaneous(root: Path) -> None:
    """Native HIKARI hybrid of the useful Semut/YookAI file utilities."""
    while True:
        header("Miscellaneous", "HIKARI utility lab — project files, folders & integrity")
        say(color("  TARGET", OCEAN_BLUE) + f"  {root}")
        _print_tools()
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
        except (OSError, ValueError) as exc:
            error(str(exc))
        pause()


def run(repo):
    miscellaneous(repo.root)
    return repo


OPERATION = Operation("13", "MISC", "Local utilities", "MISCELLANEOUS", run,
                      silent_summary="Utility menu returned; no terminal result was reported")
