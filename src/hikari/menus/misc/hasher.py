"""[3] FILE HASHER: SHA-256 and integrity verification."""
from __future__ import annotations

from pathlib import Path

from ...tracking import error, success
from ...ui import spinner
from ._util import file_digest, fmt_size, header


def file_hasher(root: Path) -> None:
    header("File Hasher", "SHA-256 hashing + integrity verification")
    raw = input(f"  File path [{root}]: ").strip() or str(root)
    path = Path(raw).expanduser().resolve()
    if not path.is_file():
        error("File tidak ditemukan.")
        return
    with spinner("Hashing file"):
        digest = file_digest(path)
    print(f"\n  FILE   {path}")
    print(f"  SIZE   {fmt_size(path.stat().st_size)}")
    print(f"  SHA256 {digest}")
    expected = input("\n  Expected SHA-256 (optional): ").strip().lower()
    if expected:
        success("Integrity verified.") if expected == digest.lower() else error("Integrity mismatch!")
