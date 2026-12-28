"""File manager for the GUI: browse, view, edit; optional root access through ``su``."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from ..core.home import hikari_home

MAX_TEXT = 1_000_000


def _su() -> list[str]:
    """``su``, in the global mount namespace when it supports ``-M`` (else other apps' data is hidden)."""
    program = os.environ.get("HIKARI_SU") or shutil.which("su") or "/system/bin/su"
    try:
        probe = subprocess.run([program, "-M", "-c", "true"], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return [program]
    return [program, "-M"] if probe.returncode == 0 else [program]


def as_root(script: str, data: bytes | None = None) -> bytes:
    """Run a small shell script as root. Callers must shlex.quote every path."""
    try:
        proc = subprocess.run([*_su(), "-c", script], input=data, capture_output=True, timeout=20)
    except FileNotFoundError:
        raise ValueError("su not found: this device has no root access.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("Root request timed out. Allow Termux in your root manager.") from None
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf-8", "replace").strip() or "root command failed")
    return proc.stdout


def absolute(path: str) -> Path:
    return Path(os.path.abspath(os.path.expanduser(path or "~")))


def list_dir(path: str, root: bool = False) -> dict:
    folder = absolute(path)
    entries = []
    if root:
        for name in as_root(f"ls -1Ap {shlex.quote(str(folder))}").decode("utf-8", "replace").splitlines():
            entries.append({"name": name.rstrip("/"), "dir": name.endswith("/"), "size": None})
    else:
        with os.scandir(folder) as scan:
            for item in scan:
                try:
                    is_dir = item.is_dir()
                    size = None if is_dir else item.stat().st_size
                except OSError:
                    is_dir, size = False, None
                entries.append({"name": item.name, "dir": is_dir, "size": size})
    entries.sort(key=lambda e: (not e["dir"], e["name"].lower()))
    return {"path": str(folder), "parent": str(folder.parent), "entries": entries, "root": root}


def read_text(path: str, root: bool = False) -> dict:
    target = absolute(path)
    if root:
        data = as_root(f"head -c {MAX_TEXT + 1} {shlex.quote(str(target))}")
        mtime = 0
    else:
        if not target.is_file():
            raise ValueError("Not a regular file.")
        with target.open("rb") as handle:
            data = handle.read(MAX_TEXT + 1)
        mtime = target.stat().st_mtime_ns
    if len(data) > MAX_TEXT:
        raise ValueError("File is larger than 1 MB; open it in an editor app.")
    if b"\0" in data:
        raise ValueError("Binary file; nothing to show.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("File is not UTF-8 text; editing it here would damage it.") from None
    return {"path": str(target), "content": text, "mtime": str(mtime), "root": root}


def save_text(path: str, content: str, mtime: str = "0", root: bool = False) -> dict:
    """Overwrite in place (keeps mode and owner). Root saves keep ``<name>.hv.bak``."""
    target = absolute(path)
    data = content.encode("utf-8")
    if root:
        quoted = shlex.quote(str(target))
        backup = shlex.quote(str(target) + ".hv.bak")
        as_root(f"[ -f {quoted} ] && cp -p {quoted} {backup} && cat > {quoted}", data)
        return {"path": str(target), "mtime": "0"}
    if target.exists() and mtime != "0" and str(target.stat().st_mtime_ns) != mtime:
        raise ValueError("File changed on disk since it was opened. Reload before saving.")
    target.write_bytes(data)
    return {"path": str(target), "mtime": str(target.stat().st_mtime_ns)}


def operate(op: str, path: str, name: str = "") -> str:
    """mkdir / newfile / rename / trash. Never overwrites, never deletes permanently."""
    target = absolute(path)
    if op in {"mkdir", "newfile", "rename"} and (not name or "/" in name or name in {".", ".."}):
        raise ValueError("Use a plain name without '/'.")
    if op == "mkdir":
        (target / name).mkdir()
        return str(target / name)
    if op == "newfile":
        (target / name).open("x").close()
        return str(target / name)
    if op == "rename":
        destination = target.with_name(name)
        if destination.exists():
            raise ValueError(f"{name} already exists.")
        target.rename(destination)
        return str(destination)
    if op == "trash":
        if target == Path.home() or target == Path(target.anchor) or (target / ".git").exists():
            raise ValueError("Refusing to trash a home, root or repository folder.")
        bin_dir = hikari_home() / "trash" / str(time.time_ns())
        bin_dir.mkdir(parents=True)
        shutil.move(str(target), str(bin_dir / target.name))
        return str(bin_dir / target.name)
    raise ValueError("Unknown file operation.")
