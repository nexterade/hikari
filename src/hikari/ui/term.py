"""Low-level terminal helpers: width, clearing, color and ANSI-aware measuring."""
from __future__ import annotations

import os
import re
import shutil
import sys

from .theme import RESET

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def terminal_width() -> int:
    try:
        return max(24, shutil.get_terminal_size(fallback=(80, 24)).columns)
    except OSError:
        return 80


def clear_screen() -> None:
    if not sys.stdout.isatty():
        return
    print("\033[3J\033[H\033[2J", end="", flush=True)


def color_enabled() -> bool:
    return not (os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb" or not sys.stdout.isatty())


def color(text: str, code: str) -> str:
    if not color_enabled():
        return text
    return f"{code}{text}{RESET}"


def strip_ansi(text: str) -> str:
    return _ANSI.sub("", text)


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


def rule(width: int, char: str = "─") -> str:
    return char * max(12, width - 2)


def panel_width() -> int:
    """Width used by the dashboard rules (capped so wide terminals stay readable)."""
    return max(24, min(terminal_width(), 88))
