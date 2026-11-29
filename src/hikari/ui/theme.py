"""Single source of truth for HIKARI's colors and glyphs.

Ocean Blue = primary accent, Surge Green = field labels, Purple = HIKARI brand only,
grays = structure. Falls back to the basic 16-color codes on terminals without 256 colors.
"""
from __future__ import annotations

import os

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

_SUPPORTS_256 = (
    os.environ.get("COLORTERM") in {"truecolor", "24bit"}
    or "256" in os.environ.get("TERM", "")
    or os.environ.get("TERM", "").startswith("xterm")
)


def _c(code256: str, fallback: str) -> str:
    return code256 if _SUPPORTS_256 else fallback


OCEAN_BLUE = _c("\033[38;5;45m", "\033[96m")        # primary accent
OCEAN_BOLD = _c("\033[1;38;5;45m", "\033[1;96m")
SURGE_GREEN = _c("\033[38;5;49m", "\033[92m")       # field labels
PURPLE_DINO = _c("\033[38;5;165m", "\033[95m")      # brand / prompt accents
PURPLE_BOLD = _c("\033[1;38;5;165m", "\033[1;95m")  # HIKARI wordmark
GRAY_BORDER = _c("\033[38;5;238m", "\033[90m")      # rules and separators
GRAY_VALUE = _c("\033[38;5;245m", "\033[37m")       # values and metadata
VALUE_WHITE = "\033[97m"                            # values in the banner info block

# Semantic names used by the UI and the menus.
ACCENT = OCEAN_BLUE
ACCENT_BOLD = OCEAN_BOLD
LABEL = SURGE_GREEN
VALUE = GRAY_VALUE
BORDER = GRAY_BORDER
BRAND = PURPLE_BOLD
PROMPT = PURPLE_DINO

IDENTITY = "◈"
SEP = "▸"
