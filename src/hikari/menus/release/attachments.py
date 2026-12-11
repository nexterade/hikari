"""Extra files ("attachments") uploaded as GitHub Release assets next to the release notes."""
from __future__ import annotations

import glob
from pathlib import Path

from ...tracking import success, warning
from ...ui import ask_choice, color, confirm
from ...ui.theme import BOLD, DIM, GRAY_VALUE, OCEAN_BLUE
from ..misc._util import fmt_size

MAX_ASSET_BYTES = 2 * 1024**3  # GitHub's per-asset limit (2 GiB)
SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".kdbx")
SENSITIVE_NAMES = (".env", ".netrc", "id_rsa", "id_ed25519", "id_ecdsa", "credentials.json")


def is_sensitive(path: Path) -> bool:
    name = path.name.lower()
    return name in SENSITIVE_NAMES or name.startswith(".env.") or name.endswith(SENSITIVE_SUFFIXES)


def resolve_attachments(raw: str, root: Path) -> list[Path]:
    """Turn one user-typed path or glob into validated absolute file paths.

    Relative paths are resolved against the project root. Raises ValueError with a
    user-facing message when nothing valid matches.
    """
    text = raw.strip().strip("'\"")
    if not text:
        raise ValueError("Path kosong.")
    pattern = Path(text).expanduser()
    if not pattern.is_absolute():
        pattern = Path(root) / pattern
    matches = sorted(glob.glob(str(pattern))) if glob.has_magic(str(pattern)) else [str(pattern)]
    if not matches:
        raise ValueError(f"Tidak ada file yang cocok dengan: {text}")
    found: list[Path] = []
    for item in matches:
        path = Path(item)
        if path.is_dir():
            if len(matches) == 1:
                raise ValueError(f"{path} adalah folder. Pilih file, atau pakai pola seperti {path}/*.zip")
            continue  # a glob may match folders too; only files are attachments
        if not path.is_file():
            raise ValueError(f"File tidak ditemukan: {path}")
        path = path.resolve()
        if "#" in path.name:
            raise ValueError(f"Nama file tidak boleh memuat '#' (dipakai gh untuk label aset): {path.name}")
        size = path.stat().st_size
        if size == 0:
            raise ValueError(f"File kosong tidak bisa diunggah: {path.name}")
        if size > MAX_ASSET_BYTES:
            raise ValueError(f"{path.name} ({fmt_size(size)}) melebihi batas 2 GB per aset GitHub.")
        found.append(path)
    if not found:
        raise ValueError(f"Tidak ada file (hanya folder) yang cocok dengan: {text}")
    return found


def merge_attachments(current: list[Path], new: list[Path]) -> list[Path]:
    """Append ``new`` to ``current``, rejecting duplicate asset names (GitHub requires unique names)."""
    merged = list(current)
    for path in new:
        if path in merged:
            continue
        clash = next((p for p in merged if p.name == path.name), None)
        if clash:
            raise ValueError(f"Nama aset '{path.name}' sudah dipakai oleh {clash}. Nama aset harus unik.")
        merged.append(path)
    return merged


def validate_all(paths: list[Path]) -> list[Path]:
    """Re-check every attachment (files can vanish between selection and publishing)."""
    checked: list[Path] = []
    for path in paths:
        checked = merge_attachments(checked, resolve_attachments(str(path), path.parent))
    return checked


def show_attachments(files: list[Path]) -> None:
    if not files:
        print(f"  {color('ATTACHMENTS', DIM)}  (none)")
        return
    total = sum(p.stat().st_size for p in files)
    print(f"  {color('ATTACHMENTS', OCEAN_BLUE)}  {len(files)} file(s), {fmt_size(total)}")
    for index, path in enumerate(files, 1):
        print(f"    {color(f'[{index}]', DIM)} {color(path.name, BOLD + GRAY_VALUE)}  {color(fmt_size(path.stat().st_size), DIM)}  {color(str(path.parent), DIM)}")


def _add(files: list[Path], root: Path) -> list[Path]:
    print("  Masukkan path file (boleh pola, mis. hasil/zip/*.zip). Path relatif dihitung dari folder proyek.")
    raw = input("  File: ")
    if not raw.strip():
        return files
    try:
        new = resolve_attachments(raw, root)
        merged = merge_attachments(files, new)
    except ValueError as exc:
        warning(str(exc))
        return files
    flagged = [p for p in new if is_sensitive(p)]
    if flagged:
        warning("File ini mirip kunci/kredensial: " + ", ".join(p.name for p in flagged))
        if not confirm("Tetap lampirkan ke release PUBLIK?"):
            warning("Tidak dilampirkan.")
            return files
    added = len(merged) - len(files)
    success(f"{added} file ditambahkan." if added else "File itu sudah ada di daftar.")
    return merged


def _remove(files: list[Path]) -> list[Path]:
    if not files:
        warning("Belum ada lampiran.")
        return files
    raw = input("  Nomor yang dihapus: ").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= len(files):
        warning("Nomor tidak valid.")
        return files
    removed = files[int(raw) - 1]
    return [p for p in files if p != removed]


def collect_attachments(root: Path, initial: list[Path] | None = None) -> list[Path]:
    """Interactive attachment picker. Returns the chosen files (possibly empty)."""
    files = list(initial or [])
    if not files and not confirm("Lampirkan file lain (aset) ke release ini?"):
        return []
    while True:
        print()
        show_attachments(files)
        print("\n  [1] Add file")
        print("  [2] Remove file")
        print("  [3] Clear all")
        print("  [0] Done")
        choice = ask_choice()
        if choice in {"0", ""}:
            return files
        if choice == "1":
            files = _add(files, root)
        elif choice == "2":
            files = _remove(files)
        elif choice == "3":
            files = []
        else:
            warning("Unknown choice. Select 1, 2, 3, or 0.")
