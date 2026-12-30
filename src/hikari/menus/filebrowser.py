"""Numbered list of changed files; pick a number to see the details."""
from __future__ import annotations

from ..core.filedetail import GROUPS, changed_files, file_detail
from ..core.repo import GitRepo
from ..tracking import warning
from ..ui import color, section
from ..ui.paint import ask, say
from ..ui.theme import DIM, OCEAN_BLUE, PURPLE_DINO, VALUE_WHITE


def _print_list(items: list[dict]) -> None:
    section("Changed files")
    for key, title in GROUPS:
        group = [(n, item) for n, item in enumerate(items, 1) if item["kind"] == key]
        if group:
            say(f"\n  {title.upper()} ({len(group)})")
            for number, item in group:
                say(f"  [{number}] {item['path']}")


def _show(repo: GitRepo, item: dict) -> None:
    facts, body, is_diff = file_detail(repo, item)
    say("\n  FILE DETAIL\n  " + "─" * 46)
    for label, value in facts:
        say(f"  {label:<14}{value}")
    say("  " + "─" * 46)
    for line in body:
        code = DIM
        if not is_diff:
            code = VALUE_WHITE
        elif line.startswith("+") and not line.startswith("+++"):
            code = OCEAN_BLUE
        elif line.startswith("-") and not line.startswith("---"):
            code = PURPLE_DINO
        elif line.startswith(" "):
            code = VALUE_WHITE
        print("  " + color(line, code))


def browse_changes(repo) -> None:
    """Loop until ENTER. Does nothing for local folders or a clean tree."""
    if not isinstance(repo, GitRepo):
        return
    items = changed_files(repo)
    if not items:
        return
    _print_list(items)
    while True:
        try:
            choice = ask("\n  File number for details (L = list, ENTER = back): ").strip()
        except (EOFError, OSError):  # no usable terminal
            return
        if choice in {"", "0"}:
            return
        if choice.lower() == "l":
            _print_list(items)
        elif choice.isdigit() and 1 <= int(choice) <= len(items):
            _show(repo, items[int(choice) - 1])
        else:
            warning("That number is not in the list.")
