# Keamanan HIKARI ./GIT

Versi yang diperbaiki: rilis terbaru.

Laporkan celah lewat GitHub Security Advisory (tab Security di repo), bukan issue publik.

Yang perlu diketahui:
- HIKARI tidak menyimpan kredensial GitHub; semua lewat `gh`.
- Deteksi file rahasia hanya pola umum. Tetap pakai `.gitignore`.
- FORCE SYNC menyimpan cadangan di `refs/hikari/backup/` dan `git stash`.
- `hikari gui` hanya mendengarkan `127.0.0.1` dan butuh token per sesi. Siapa pun yang memegang alamat bertoken bisa
  mengubah file dan menjalankan perintah sebagai user kamu; jangan dibagikan.
- Tombol `# root` di GUI menjalankan `su`. Berikan izin root hanya bila memang perlu.
