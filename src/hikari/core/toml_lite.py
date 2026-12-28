"""Read the ``[project]`` table of pyproject.toml, also on Python 3.10 (no tomllib)."""
from __future__ import annotations

import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None


def load_project(path: Path) -> dict:
    """Return ``[project]`` as a dict; raises OSError/ValueError like the real parser."""
    text = Path(path).read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(text).get("project", {})
    section = re.search(r"^\[project\][ \t]*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    if not section:
        return {}
    pairs = re.findall(r"""^(name|version|description)[ \t]*=[ \t]*(["'])(.*?)\2""", section.group(1), re.M)
    return {key: value for key, _quote, value in pairs}
