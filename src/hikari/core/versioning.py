"""Detect a project's own declared version (never from Git tags)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .toml_lite import load_project

# Only explicit version statements count in prose files, never any x.y.z in the text.
_HEADING = r"^##[ \t]+\[?v?(\d+\.\d+\.\d+)"
_PROSE = (r"(?:\bversion\b[ \t]*[:=]?[ \t]*\**v?|badge/version-v?|\bversi\b[ \t]*[:=]?[ \t]*v?)(\d+\.\d+\.\d+)"
          r"|^#[^\n]*?\bv(\d+\.\d+\.\d+)")


def detect_local_version(root: Path) -> tuple[str | None, str | None]:
    structured: list[tuple[str, str]] = [
        ("pyproject.toml", "pyproject.toml"),
        ("package.json", "package.json"),
        ("VERSION", "VERSION"),
        ("version.txt", "version.txt"),
        ("PROJECT_STATE.json", "PROJECT_STATE.json"),
    ]
    for filename, source in structured:
        path = root / filename
        if not path.is_file():
            continue
        try:
            if filename == "pyproject.toml":
                value = load_project(path).get("version")
            elif filename == "package.json":
                data = json.loads(path.read_text(encoding="utf-8"))
                value = data.get("version")
            elif filename == "PROJECT_STATE.json":
                data = json.loads(path.read_text(encoding="utf-8"))
                value = data.get("version") or data.get("project", {}).get("version")
            else:
                value = path.read_text(encoding="utf-8").strip()
            if value:
                match = re.search(r"\bv?(\d+\.\d+\.\d+)\b", str(value))
                if match:
                    return f"v{match.group(1)}", source
        except (OSError, UnicodeError, ValueError, TypeError):
            continue
    for filename in ("CHANGELOG.md", "README.md", "README.rst", "README.txt", "PROJECT_STATE.json", "PROJECT_CONTINUATION.md"):
        path = root / filename
        if not path.is_file():
            continue
        try:
            pattern = _HEADING if filename == "CHANGELOG.md" else _PROSE
            match = re.search(pattern, path.read_text(encoding="utf-8"), re.I | re.M)
            if match:
                return f"v{next(g for g in match.groups() if g)}", filename
        except (OSError, UnicodeError):
            continue
    return None, None
