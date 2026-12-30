"""[2] SCAN: file inventory and change scan."""
from __future__ import annotations

from ..ui.paint import say
from ..tracking import set_action_outcome
from ..ui import section, spinner
from .base import Operation
from .filebrowser import browse_changes


def run(repo):
    section("Change scanner")
    with spinner("Scanning working tree"):
        text = repo.scan_text()
    say(text)
    set_action_outcome("SUCCESS", "Project inventory and change scan completed")
    browse_changes(repo)
    return repo


OPERATION = Operation("2", "SCAN", "Review files and changes", "SCAN", run)
