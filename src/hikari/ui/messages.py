"""Section headings, status lines, spinner and footer."""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import contextmanager

from .paint import paint
from .term import color, panel_width, rule
from .theme import BORDER, BRAND, GRAY_BORDER, GRAY_VALUE, IDENTITY, OCEAN_BLUE, OCEAN_BOLD, PURPLE_BOLD, SEP


def section(title: str) -> None:
    print(f"\n{color('#', OCEAN_BLUE)} {color(title.upper(), OCEAN_BOLD)} {color(IDENTITY, OCEAN_BLUE)}")


def success(message: str) -> None:
    print(f"{color('✓', OCEAN_BOLD)} {paint(message)}")


def warning(message: str) -> None:
    print(f"{color('⚠', PURPLE_BOLD)} {paint(message)}")


def error(message: str) -> None:
    print(f"{color('✗', PURPLE_BOLD)} {paint(message)}")


_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


_active = False


@contextmanager
def spinner(message: str):
    """Animated progress line with elapsed time on a TTY; silent when piped or with NO_COLOR.

    Nested spinners stay silent, so the outer one owns the line.
    """
    global _active
    animated = sys.stdout.isatty() and not os.environ.get("NO_COLOR") and not _active
    stop = threading.Event()
    thread = None
    if animated:
        _active = True
        started = time.monotonic()

        def animate():
            i = 0
            while not stop.is_set():
                waited = int(time.monotonic() - started)
                clock = color(f" {waited}s", GRAY_VALUE) if waited else ""
                dots = "." * (i // 4 % 4)
                print(f"\r\033[2K{color(_FRAMES[i % len(_FRAMES)], PURPLE_BOLD)} {color(message, OCEAN_BOLD)}"
                      f"{color(dots, OCEAN_BLUE)}{clock}", end="", flush=True)
                i += 1
                stop.wait(0.08)

        thread = threading.Thread(target=animate, daemon=True)
        thread.start()
    try:
        yield
    finally:
        stop.set()
        if thread is not None:
            thread.join(timeout=0.2)
            print("\r\033[2K", end="", flush=True)
            _active = False


def footer() -> None:
    width = panel_width()
    line = rule(width)
    sep = color("  " + SEP + "  ", GRAY_BORDER)
    print()
    print(color(line, BORDER))
    if width < 60:
        print(color("  HIKARI", BRAND) + sep + color("deterministic git", GRAY_VALUE))
        print(color("  GitHub via gh  " + SEP + "  credentials stay external ", GRAY_VALUE) + color(IDENTITY, OCEAN_BLUE))
    else:
        print(
            color("  HIKARI", BRAND) + sep + color("deterministic git", GRAY_VALUE) + sep
            + color("GitHub via gh", GRAY_VALUE) + sep
            + color("credentials stay external ", GRAY_VALUE) + color(IDENTITY, OCEAN_BLUE)
        )
