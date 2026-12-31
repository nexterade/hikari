"""Section headings, status lines, spinner and footer."""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import contextmanager

from .paint import paint
from .term import color, panel_width, rule
from .theme import BORDER, BRAND, MUTED, IDENTITY, ACCENT, ACCENT_BOLD, DANGER, WARN, SEP


def section(title: str) -> None:
    print(f"\n{color('#', ACCENT)} {color(title.upper(), ACCENT_BOLD)} {color(IDENTITY, ACCENT)}")


def success(message: str) -> None:
    print(f"{color('✓', ACCENT_BOLD)} {paint(message)}")


def warning(message: str) -> None:
    print(f"{color('⚠', WARN)} {paint(message)}")


def error(message: str) -> None:
    print(f"{color('✗', DANGER)} {paint(message)}")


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
                clock = color(f" {waited}s", MUTED) if waited else ""
                dots = "." * (i // 4 % 4)
                print(f"\r\033[2K{color(_FRAMES[i % len(_FRAMES)], BRAND)} {color(message, ACCENT_BOLD)}"
                      f"{color(dots, ACCENT)}{clock}", end="", flush=True)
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
    sep = color("  " + SEP + "  ", BORDER)
    print()
    print(color(line, BORDER))
    if width < 60:
        print(color("  HIKARI", BRAND) + sep + color("deterministic git", MUTED))
        print(color("  GitHub via gh  " + SEP + "  credentials stay external ", MUTED) + color(IDENTITY, ACCENT))
    else:
        print(
            color("  HIKARI", BRAND) + sep + color("deterministic git", MUTED) + sep
            + color("GitHub via gh", MUTED) + sep
            + color("credentials stay external ", MUTED) + color(IDENTITY, ACCENT)
        )
