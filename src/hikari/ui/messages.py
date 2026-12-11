"""Section headings, status lines, spinner and footer."""
from __future__ import annotations

import os
import sys
import threading
from contextlib import contextmanager

from .term import color, panel_width, rule, visible_len
from .theme import BORDER, BRAND, GRAY_BORDER, GRAY_VALUE, IDENTITY, OCEAN_BLUE, OCEAN_BOLD, SEP


def section(title: str) -> None:
    print(f"\n{color('#', OCEAN_BLUE)} {color(title.upper(), OCEAN_BOLD)} {color(IDENTITY, OCEAN_BLUE)}")


def success(message: str) -> None:
    print(f"{color('✓', OCEAN_BLUE)} {message}")


def warning(message: str) -> None:
    print(f"{color('⚠', OCEAN_BLUE)} {message}")


def error(message: str) -> None:
    print(f"{color('✗', OCEAN_BLUE)} {message}")


_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


@contextmanager
def spinner(message: str):
    """Animated progress line on a TTY; silent when piped or when NO_COLOR is set."""
    animated = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    stop = threading.Event()
    thread = None
    if animated:
        def animate():
            i = 0
            while not stop.is_set():
                print(f"\r{color(_FRAMES[i % len(_FRAMES)], OCEAN_BLUE)} {message}", end="", flush=True)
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
            print("\r" + " " * (visible_len(message) + 4) + "\r", end="", flush=True)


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
