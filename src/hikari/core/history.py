"""Per-project action history, stored outside the target repository."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .home import hikari_home, project_key

MAX_RECORDS = 30
_warned_about_history = False


def action_log_path(root) -> Path:
    """History file for the project at ``root`` (never inside the repository)."""
    return hikari_home() / "action-status" / f"{project_key(root)}.json"


def read_actions(root) -> list[dict]:
    try:
        records = json.loads(action_log_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return records if isinstance(records, list) else []


def record_action(root, action: str, status: str, detail: str = "") -> None:
    """Persist minimal action metadata; never store command output or credentials."""
    global _warned_about_history
    path = action_log_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        records = read_actions(root)
        records.append({
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "action": action[:48],
            "status": status[:24],
            "detail": detail[:180],
        })
        path.write_text(json.dumps(records[-MAX_RECORDS:], indent=2), encoding="utf-8")
    except OSError as exc:
        # Logging must not block the operation, but disabled history must be visible.
        if not _warned_about_history:
            print(f"  (action history disabled: {exc.strerror or exc})", file=sys.stderr)
            _warned_about_history = True
