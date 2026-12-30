"""[7] HIKARI ./SSH: launch the bundled SSH connection manager (Bash script, built for Termux)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ...ui.paint import say
from ...tracking import error, success, warning
from ...ui import confirm
from ._util import header

SCRIPT = Path(__file__).resolve().parents[2] / "resources" / "hikari-ssh.sh"


def ssh_manager(root: Path) -> None:
    header("HIKARI ./SSH", "SSH connection manager — OpenWrt, routers, VPS (data in ~/.config/hikari-ssh)")
    if not SCRIPT.is_file():
        error(f"Script hikari-ssh.sh tidak ditemukan di instalasi: {SCRIPT}")
        return
    bash = shutil.which("bash")
    if not bash:
        error("bash tidak ditemukan. Di Termux: pkg install bash openssh")
        return
    if not shutil.which("ssh"):
        warning("OpenSSH belum terpasang; script akan menawarkan instalasi (pkg install openssh).")
    say("  Membuka HIKARI ./SSH. Pilih 0 di menunya untuk kembali ke HIKARI.")
    if not confirm("Buka sekarang?"):
        warning("Dibatalkan.")
        return
    try:
        # Interactive child: inherit stdin/stdout so the menu works; never use a shell string.
        code = subprocess.run([bash, str(SCRIPT)], cwd=Path.home()).returncode
    except KeyboardInterrupt:
        say()
        warning("HIKARI ./SSH dihentikan (Ctrl+C).")
        return
    if code:
        warning(f"HIKARI ./SSH selesai dengan kode keluar {code}.")
    else:
        success("Kembali dari HIKARI ./SSH.")
