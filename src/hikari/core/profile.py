"""Repository profile: the pre-selected part of the About proposal."""
from __future__ import annotations

from pathlib import Path

from .about import propose_description, propose_topics, shorten
from .toml_lite import load_project


def generate_repository_profile(root: Path) -> dict[str, object]:
    """Return About/Topics suggestions read from the project, without network or AI access."""
    root = Path(root)
    try:
        name = str(load_project(root / "pyproject.toml").get("name") or root.name).strip()
    except (OSError, UnicodeError, ValueError):
        name = root.name
    description, source = propose_description(root)
    return {
        "name": name,
        "description": shorten(description, 300),
        "topics": [topic.name for topic in propose_topics(root) if topic.selected],
        "source": f"{source or 'no description found in project'}; project files only, no network/AI",
    }
