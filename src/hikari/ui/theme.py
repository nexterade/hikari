"""Single source of truth for HIKARI's colors and glyphs: the HFCP "Hikari Green" palette.

Green is the signal (brand, headings, keys, good state), amber is a warning, pink is danger,
blue marks numbers and hashes, grays are structure. Uses 24-bit color when the terminal offers it,
otherwise the nearest 256-color entry, otherwise the basic 16 colors.
"""
from __future__ import annotations

import os

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

_TERM = os.environ.get("TERM", "")
_TRUECOLOR = os.environ.get("COLORTERM") in {"truecolor", "24bit"}
_SUPPORTS_256 = "256" in _TERM or _TERM.startswith("xterm")
_STEPS = (0, 95, 135, 175, 215, 255)


def _nearest_256(rgb: tuple[int, int, int]) -> int:
    def distance(other):
        return sum((a - b) ** 2 for a, b in zip(rgb, other))

    cube = [min(range(6), key=lambda i: abs(_STEPS[i] - v)) for v in rgb]
    gray = min(range(24), key=lambda i: distance((8 + i * 10,) * 3))
    if distance((8 + gray * 10,) * 3) < distance(tuple(_STEPS[i] for i in cube)):
        return 232 + gray
    return 16 + 36 * cube[0] + 6 * cube[1] + cube[2]


def _c(hex_color: str, basic: int) -> str:
    rgb = tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    if _TRUECOLOR:
        return "\033[38;2;%d;%d;%dm" % rgb
    if _SUPPORTS_256:
        return f"\033[38;5;{_nearest_256(rgb)}m"
    return f"\033[{basic}m"


GREEN = _c("#2BEE34", 92)            # accent
GREEN_STRONG = _c("#74FF79", 92)     # keys, versions, good values
AMBER = _c("#FFC247", 93)            # warnings, pending changes
PINK = _c("#E6A2D0", 95)             # errors, removals
BLUE = _c("#8FC5FF", 94)             # numbers, hashes
MUTED = _c("#A7A7A7", 37)            # values and metadata
LINE = _c("#858B82", 90)             # rules and separators
TEXT = _c("#F2F2F2", 97)             # primary values

# Semantic names used by the UI and the menus.
ACCENT = GREEN
ACCENT_BOLD = BOLD + GREEN
LABEL = GREEN
VALUE = MUTED
BORDER = LINE
BRAND = BOLD + GREEN
PROMPT = GREEN
KEY = BOLD + GREEN_STRONG
WARN = BOLD + AMBER
DANGER = BOLD + PINK

IDENTITY = "◈"
SEP = "▸"
