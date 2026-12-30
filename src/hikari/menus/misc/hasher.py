"""[3] FILE HASHER: SHA-256 and integrity verification."""
from __future__ import annotations

from pathlib import Path

from ...ui.paint import ask, say
from ...tracking import error, success
from ...ui import spinner
from ._util import file_digest, fmt_size, header


def file_hasher(root: Path) -> None:
    header("File Hasher", "SHA-256 hashing + integrity verification")
    raw = ask(f"  File path [{root}]: ").strip() or str(root)
    path = Path(raw).expanduser().resolve()
    if not path.is_file():
        error("File tidak ditemukan.")
        return
    with spinner("Hashing file"):
        digest = file_digest(path)
    say(f"\n  FILE   {path}")
    say(f"  SIZE   {fmt_size(path.stat().st_size)}")
    say(f"  SHA256 {digest}")
    expected = ask("\n  Expected SHA-256 (optional): ").strip().lower()
    if expected:
        success("Integrity verified.") if expected == digest.lower() else error("Integrity mismatch!")
