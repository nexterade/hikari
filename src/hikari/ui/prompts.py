"""Interactive prompts shared by every menu."""
from __future__ import annotations

from .paint import paint
from .term import color
from .theme import DIM, PROMPT


def confirm(prompt: str) -> bool:
    """Ask a yes/no question. Anything except y/yes is NO (risky actions default to N)."""
    return input(paint(f"  {prompt} [y/N] ")).strip().lower() in {"y", "yes"}


def ask_choice() -> str:
    """Read a sub-menu choice with the standard purple prompt."""
    return input(color("\n  ❯ ", PROMPT)).strip()


def pause(text: str = "\n  Press ENTER to return to operations... ") -> None:
    input(color(text, DIM))
