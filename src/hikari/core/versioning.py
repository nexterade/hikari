"""Detect a project's own declared version (never from Git tags)."""
from __future__ import annotations

import json
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None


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
            if filename == "pyproject.toml" and tomllib is not None:
                data = tomllib.loads(path.read_text(encoding="utf-8"))
                value = data.get("project", {}).get("version")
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
            match = re.search(r"(?<!\d)v?(\d+\.\d+\.\d+)", path.read_text(encoding="utf-8"), re.I)
            if match:
                return f"v{match.group(1)}", filename
        except (OSError, UnicodeError):
            continue
    return None, None
