"""MANAGE: where the HIKARI history report lives and what it holds."""
from __future__ import annotations

from ...core.journal import read_entries, report_paths, set_report_dir
from ...tracking import success, warning
from ...ui import section
from ...ui.paint import ask, say


def history_report(repo, choose_folder: bool = True) -> None:
    section("HIKARI history")
    entries = read_entries(repo.root)
    for entry in entries[-10:][::-1]:
        say(f"  • {entry.get('time', '')[:16]}  {entry.get('action', '')}  {entry.get('status', '')}")
    if not entries:
        say("  No actions recorded yet.")
    json_path, md_path = report_paths(repo.root)
    say(f"\n  Markdown      {md_path}\n  JSON          {json_path}")
    if not choose_folder:
        return
    folder = ask("\n  New report folder (ENTER = keep): ").strip()
    if folder:
        try:
            success(f"Reports will be saved in {set_report_dir(folder)} from the next action.")
        except OSError as exc:
            warning(f"Could not use that folder: {exc.strerror or exc}")
