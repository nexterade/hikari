"""Spot files and lines that look like credentials before they leave the machine."""
from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

from .porcelain import parse_porcelain

SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".kdbx")
SECRET_NAMES = (".env", ".netrc", "credentials.json")
_SAFE_ENV = ("example", "sample", "template")
_CONTENT_RE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bghp_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}|\bAKIA[0-9A-Z]{16}\b")
_SCAN_LIMIT = 256_000


def is_secret_name(path: str | Path) -> bool:
    name = PurePosixPath(str(path).replace("\\", "/")).name.lower()
    if name.endswith(".pub"):
        return False
    if name.startswith(".env."):
        return not any(word in name for word in _SAFE_ENV)
    return (name in SECRET_NAMES or name.endswith(SECRET_SUFFIXES)
            or name.startswith(("id_rsa", "id_ed25519", "id_ecdsa")))


def has_secret_content(path: Path) -> bool:
    try:
        if path.is_symlink() or not path.is_file():
            return False
        with path.open("rb") as handle:
            data = handle.read(_SCAN_LIMIT)
    except OSError:
        return False
    return b"\0" not in data and bool(_CONTENT_RE.search(data.decode("utf-8", "ignore")))


def secret_changes(repo) -> list[str]:
    """Changed (not deleted) paths that look like secrets, by name or by content."""
    raw = repo.run("status", "--porcelain=v1", "-z", "-uall", check=False, strip=False)
    found = []
    for code, path, _original in parse_porcelain(raw):
        if "D" in code:
            continue
        if is_secret_name(path) or has_secret_content(repo.root / path):
            found.append(path)
    return found
