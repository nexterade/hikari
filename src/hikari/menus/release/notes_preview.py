"""Release-notes preview / edit / draft flow."""
from __future__ import annotations

from ...ui.paint import ask, say
from ...core.release import load_release_draft, save_release_draft
from ...core.repo import GitRepo
from ...tracking import success, warning
from ...ui import ask_choice


def edit_release_notes(initial: str) -> str:
    """Collect a multiline Markdown replacement; a single dot ends editing."""
    say("  Enter release notes one line at a time. A single '.' on its own line finishes.")
    if initial:
        say("  Existing notes are shown above; enter the replacement from scratch.")
    lines: list[str] = []
    while True:
        try:
            line = ask("  | ")
        except EOFError:
            break
        if line == ".":
            break
        lines.append(line)
    edited = "\n".join(lines).strip()
    if not edited:
        warning("Edited release notes are empty; keeping the previous draft.")
        return initial
    return edited


def release_notes_preview(repo: GitRepo, target_version: str, notes: str) -> str | None:
    """Interactive preview/edit/load/save flow; returns None when cancelled."""
    while True:
        saved = None
        try:
            saved = load_release_draft(repo.root, target_version)
        except (OSError, UnicodeError, ValueError) as exc:
            warning(f"Could not read saved release-note draft: {exc}")
        say(f"\n  RELEASE NOTES PREVIEW — {target_version}\n")
        print(f"{notes}\n")
        say("  [1] Use these notes")
        say("  [2] Edit notes")
        say(f"  [3] Load saved draft {'(available)' if saved else '(none saved)'}")
        say("  [4] Save current notes as draft")
        say("  [0] Cancel release")
        choice = ask_choice()
        if choice == "1":
            return notes
        if choice == "2":
            notes = edit_release_notes(notes)
            continue
        if choice == "3":
            if not saved:
                warning("No saved draft exists for this project and version.")
                continue
            notes = saved
            continue
        if choice == "4":
            try:
                path = save_release_draft(repo.root, target_version, notes)
            except (OSError, UnicodeError, ValueError) as exc:
                warning(f"Could not save release-note draft: {exc}")
            else:
                success(f"Release-note draft saved outside the repository: {path}")
            continue
        if choice == "0" or not choice:
            warning("Release cancelled. No changes were made.")
            return None
        warning("Unknown choice. Select 1, 2, 3, 4, or 0.")
