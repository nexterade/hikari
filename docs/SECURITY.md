# Keamanan HIKARI ./GIT

Versi yang diperbaiki: rilis terbaru.

Laporkan celah lewat GitHub Security Advisory (tab Security di repo), bukan issue publik.

Yang perlu diketahui:
- HIKARI tidak menyimpan kredensial GitHub; semua lewat `gh`.
- Deteksi file rahasia hanya pola umum. Tetap pakai `.gitignore`.
- FORCE SYNC menyimpan cadangan di `refs/hikari/backup/` dan `git stash`.
