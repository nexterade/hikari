"""LocalProject: a plain folder that can be inspected before Git exists."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .errors import GitError
from .fsutil import human_size, inventory_lines, iter_project_files, project_inventory
from .permissions import permission_help, write_access_report
from .repo import GitRepo
from .versioning import detect_local_version


class LocalProject:
    """Project target that does not require Git.

    HIKARI can inspect and manage a plain folder first, then initialize Git
    later from the same console.
    """

    def __init__(self, path: Path):
        self.root = path.expanduser().resolve()
        if not self.root.exists() or not self.root.is_dir():
            raise GitError(f"project folder not found: {self.root}")

    @property
    def name(self) -> str:
        return self.root.name

    def local_version(self) -> tuple[str | None, str | None]:
        # Reuse the exact local metadata detection logic without touching Git.
        return detect_local_version(self.root)

    def branch(self) -> str:
        return "(local only)"

    def remote(self) -> str:
        return "(none)"

    def status_porcelain(self) -> str:
        return ""

    def status_text(self) -> str:
        version, source = self.local_version()
        out = ["\nPROJECT STATUS", "=" * 56, f"  Project       {self.name}",
               *inventory_lines(self.root), f"  Version       {version or '(not detected)'}" + (f" ({source})" if source else ""),
               "  Git state     not initialized", "  Mode          local-only"]
        return "\n".join(out)

    def scan_text(self) -> str:
        info = project_inventory(self.root)
        out = ["\nLOCAL FILE SCAN", "=" * 56, *inventory_lines(self.root), "", "FILE TYPES"]
        ext = info["extensions"]
        if ext:
            out.extend(f"  {k:<20} {v:>5} file(s)" for k, v in sorted(ext.items(), key=lambda item: (-item[1], item[0]))[:30])
        else:
            out.append("  (no files found)")
        largest = []
        for p in iter_project_files(self.root):
            try:
                largest.append((p.stat().st_size, p))
            except OSError:
                continue
        largest.sort(key=lambda item: item[0], reverse=True)
        out.extend(["", "Largest files", *[f"  {human_size(size):>10}  {p.relative_to(self.root)}" for size, p in largest[:10]]])
        return "\n".join(out)

    def init_repo(self) -> "GitRepo":
        if not os.access(self.root, os.W_OK | os.X_OK):
            raise GitError(permission_help(self.root))
        git_dir = self.root / ".git"
        if git_dir.is_symlink() or (git_dir.exists() and not git_dir.is_dir()):
            raise GitError(f"{git_dir} already exists but is not a directory. Rename or remove it, then retry.")
        try:
            proc = subprocess.run(["git", "init"], cwd=self.root, text=True, capture_output=True)
        except FileNotFoundError:
            raise GitError("git is not installed or not on PATH. Termux: pkg install git — then retry.") from None
        if proc.returncode:
            detail = proc.stderr.strip() or proc.stdout.strip() or "git init failed"
            if "permission denied" in detail.lower():
                raise GitError(f"{detail}\n\n{permission_help(self.root)}")
            if "dubious ownership" in detail.lower():
                raise GitError(f"{detail}\n\nFix: git config --global --add safe.directory \"{self.root}\"")
            raise GitError(detail)
        return GitRepo(self.root)


def local_troubleshoot_text(root: Path) -> str:
    """Read-only diagnosis for projects that are not Git repositories yet."""
    rows = write_access_report(root)
    out = ["\nLOCAL PROJECT DIAGNOSIS (read-only)", "=" * 56, f"  Target        {root}"]
    git_path = shutil.which("git")
    out.append(f"  {'✓' if git_path else '✗'} git           {git_path or 'not found — install it (Termux: pkg install git)'}")
    for ok, label, detail in rows:
        out.append(f"  {'✓' if ok else '✗'} {label:<13} {detail}")
    if any(not ok for ok, label, _ in rows if label in {"Writable", "Enterable", ".git", "Folder"}) :
        out += ["", permission_help(root)]
    elif not git_path:
        out += ["", "Next: install Git, then use [7] REPOSITORY → [1] to initialize."]
    else:
        out += ["", "Next: everything looks fine. Use [7] REPOSITORY → [1] to initialize local Git."]
    out.append("\nSafety: diagnosis is read-only. Nothing was created, changed, or uploaded.")
    return "\n".join(out)
