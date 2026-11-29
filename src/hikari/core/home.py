"""Where HIKARI keeps its own per-user data (never inside a target repository)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


def hikari_home() -> Path:
    """Return the HIKARI data directory (``$HIKARI_HOME`` or ``~/.hikari``)."""
    return Path(os.environ.get("HIKARI_HOME", Path.home() / ".hikari"))


def project_key(root, length: int = 16) -> str:
    """Stable short identity for a project folder, used to name its data files."""
    return hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:length]


