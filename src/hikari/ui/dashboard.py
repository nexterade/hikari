"""The 13-operation dashboard: status panel, operation list, input loop and gating."""
from __future__ import annotations

import re
import textwrap

from .._version import get_version
from .header import banner
from .messages import warning
from .term import clear_screen, color, panel_width, rule, visible_len
from .theme import (BORDER, BRAND, GRAY_BORDER, GRAY_VALUE, LABEL, OCEAN_BLUE, OCEAN_BOLD, SEP, VALUE, BOLD, VALUE_WHITE, PURPLE_DINO)


def _simplify_changes(changes_raw: str) -> str:
    if "·" not in changes_raw:
        return changes_raw
    parts = [p.strip() for p in changes_raw.split("·")]
    if parts and "path" in parts[0].lower():
        parts = parts[1:]
    return ", ".join(parts) if parts else changes_raw


def _changes_color(changes_str: str) -> str:
    """Clean → gray; dirty → blue."""
    if not changes_str or changes_str.lower() in {"not inspected", "clean"}:
        return GRAY_VALUE
    numbers = [int(n) for n in re.findall(r"\b(\d+)\b", changes_str)]
    if not numbers or all(n == 0 for n in numbers):
        return GRAY_VALUE
    return OCEAN_BLUE


def target_info(context: dict) -> list:
    """Rows for the banner's info block (the project being managed)."""
    rows = [
        ("Project", context.get("name", "(not provided)")),
        ("Path", context.get("root", "(not provided)")),
        ("Branch", context.get("branch", "not inspected"), OCEAN_BLUE),
        ("Remote", context.get("remote", "(none)") or "(none)"),
    ]
    if context.get("version"):
        rows.append(("Version", context["version"], OCEAN_BLUE))
    return rows


def _field(label: str, value, width: int, value_color=None) -> None:
    pad = " " * max(1, 16 - len(label))
    prefix = f"  {color(label, LABEL)}{pad} {color(':', GRAY_BORDER)}  "
    indent = " " * visible_len(prefix)
    available = max(8, width - visible_len(prefix) - 2)
    chunks = textwrap.wrap(str(value), width=available, break_long_words=False, break_on_hyphens=False) or [""]
    vc = value_color or VALUE
    print(f"{prefix}{color(chunks[0], vc)}")
    for chunk in chunks[1:]:
        print(f"{indent}{color(chunk, vc)}")


def _print_section(title: str) -> None:
    print(f"  {color('#', OCEAN_BLUE)} {color(title, OCEAN_BOLD)}")


def _print_summary(is_git: bool, snapshot: dict, width: int) -> None:
    _print_section("DASHBOARD")
    _field("mode", "git" if is_git else "local", width, OCEAN_BLUE if is_git else GRAY_VALUE)
    if is_git:
        wt = snapshot.get("status") or snapshot.get("working_tree", "not inspected")
        _field("status" if snapshot.get("status") else "working_tree", wt, width, GRAY_VALUE if wt.upper() == "CLEAN" else PURPLE_DINO)
        changes = _simplify_changes(snapshot.get("changes", "not inspected"))
        _field("changes", changes, width, _changes_color(changes))
        _field("sync", snapshot.get("sync", "not checked"), width, GRAY_VALUE)
        _field("last_commit", snapshot.get("last_commit", "not inspected"), width)
        for key, label in (("last_update", "last_update"), ("size", "size"), ("release", "latest_release")):
            if snapshot.get(key):
                _field(label, snapshot[key], width)
    else:
        _field("version", snapshot.get("version", "not detected"), width)
        _field("files", snapshot.get("files", "use SCAN for inventory"), width)
        for key in ("last_update", "size"):
            if snapshot.get(key):
                _field(key, snapshot[key], width)
        _field("safety", "local-only; nothing is uploaded automatically", width)
    if snapshot.get("next_step"):
        _field("next", snapshot["next_step"], width, OCEAN_BOLD)


def _print_operations(operations, width: int) -> None:
    narrow = width < 50
    label_width = max(len(op.label) for op in operations)
    for op in operations:
        key = op.key.rjust(2)
        if narrow:
            print(f"  {color(SEP, GRAY_BORDER)} {color(key, OCEAN_BLUE)}  {color(op.label, BOLD + VALUE_WHITE)}")
            if op.description:
                max_desc = max(8, width - 8)
                desc = op.description[: max_desc - 3] + "..." if len(op.description) > max_desc else op.description
                print(f"      {color(desc, GRAY_VALUE)}")
            continue
        prefix_plain = f"  {SEP} {key}  {op.label.ljust(label_width)}  · "
        available = max(12, width - len(prefix_plain) - 4)
        wrapped = textwrap.wrap(op.description, width=available, break_long_words=False) or [""]
        print(
            f"  {color(SEP, GRAY_BORDER)} {color(key, OCEAN_BLUE)}  "
            f"{color(op.label.ljust(label_width), BOLD + VALUE_WHITE)}  "
            f"{color('·', GRAY_BORDER)} {color(wrapped[0], GRAY_VALUE)}"
        )
        for cont in wrapped[1:]:
            print(" " * (label_width + 8) + color(cont, GRAY_VALUE))


def _print_status_bar(is_git: bool, snapshot: dict, context: dict, version: str, line: str) -> None:
    parts = [
        color(" HIKARI", BRAND) + color(f" v{version.lstrip('v')}", GRAY_VALUE),
        color("│", GRAY_BORDER),
        color(f"● {context.get('branch', '?')}", OCEAN_BLUE),
    ]
    changes, sync = snapshot.get("changes", ""), snapshot.get("sync", "")
    if is_git and changes:
        first = changes.split(" ")[0]
        n_changes = first if first.isdigit() else ""
        parts.append(color("│", GRAY_BORDER))
        parts.append(color(f"⚠ {n_changes} change", OCEAN_BLUE) if n_changes and n_changes != "0" else color("✓ clean", GRAY_VALUE))
    if is_git and sync and "no upstream" in sync.lower():
        parts.append(color("│", GRAY_BORDER))
        parts.append(color("no upstream", GRAY_VALUE))
    print(color(line, BORDER))
    print("".join(parts))
    print(color(line, BORDER))


def menu(operations, is_git=True, has_remote=True, snapshot=None, target_context=None, version=None) -> str:
    """Show the dashboard and return the chosen operation key (``"0"`` = exit).

    ``operations`` are objects with ``key``, ``label``, ``description``, ``needs_git`` and
    ``needs_remote`` attributes (see ``hikari.menus.base.Operation``). Operations that cannot
    run in the current mode are explained and the dashboard is shown again.
    """
    snapshot = snapshot or {}
    context = target_context or {}
    version = version or get_version()
    width = panel_width()
    line = rule(width)
    valid_keys = {op.key: op for op in operations}

    while True:
        clear_screen()
        banner(version, target_info(context))
        _print_summary(is_git, snapshot, width)
        print(color(line, BORDER))
        _print_section("OPERATIONS")
        _print_operations(operations, width)
        print()
        print(f"  {color(SEP, GRAY_BORDER)} {color('0', OCEAN_BLUE)}  {color('EXIT', BOLD + VALUE_WHITE)} {color('HIKARI', BRAND)}")
        _print_status_bar(is_git, snapshot, context, version, line)

        print()
        selected = input(f"{color('❯', OCEAN_BOLD)} ").strip().upper()
        if selected in {"0", "X", "Q"}:
            return "0"
        op = valid_keys.get(selected)
        if op is None:
            warning(f"Choose an operation from 1–{len(operations)}, or 0 to exit.")
            input(f"  {color('Press ENTER to continue...', GRAY_VALUE)}")
            continue
        if op.needs_git and not is_git:
            warning("This operation needs Git. Use 7 REPOSITORY to enable local history; this does not upload files.")
            input(f"  {color('Press ENTER to continue...', GRAY_VALUE)}")
            continue
        if op.needs_remote and is_git and not has_remote:
            warning("No remote is configured. Use 7 REPOSITORY to connect one; this does not upload files by itself.")
            input(f"  {color('Press ENTER to continue...', GRAY_VALUE)}")
            continue
        return selected
