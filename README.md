# HIKARI /.LAB v2

Konsol Git/GitHub yang aman dan *offline-first* — **dibangun ulang dari awal** dengan struktur modular.
Tampilan dan alur sama dengan hikari-lab 0.9.1: dashboard 12 menu, Local Mode vs Git Mode, aksi berisiko
selalu default **N**, riwayat aksi disimpan di luar repo target. Hanya stdlib, Python ≥ 3.10.

```
[] H I K A R I /.LAB // LOCAL WORKSPACE
v2.0.0-dev · 光 · OFFLINE-FIRST · LOCAL + OPTIONAL GIT
────────────────────────────────────────────────────────────
  Project : demo
  Path    : /home/me/demo
  Branch  : main
  Remote  : https://github.com/me/demo
────────────────────────────────────────────────────────────
```

## Pasang & jalankan

```bash
pip install .
hikari            # buka dashboard di folder saat ini
hikari ~/proyek   # atau tentukan folder
hikari status --json
```

## 12 menu

| # | Menu | Fungsi |
|---|------|--------|
| 1 | STATUS | kesehatan proyek + aksi terakhir |
| 2 | SCAN | inventaris file & perubahan |
| 3 | PULL | ambil perubahan remote (fast-forward) |
| 4 | PUSH | publikasi commit, atau commit+push eksplisit |
| 5 | SYNC | sinkron terpandu / FORCE SYNC (risiko tinggi) |
| 6 | RELEASE | buat rilis, kelola tag & GitHub Release |
| 7 | REPOSITORY | init Git lokal, buat/hubungkan GitHub |
| 8 | .GITIGNORE | lihat, validasi, buat, ganti (tidak pernah diam-diam) |
| 9 | MANAGE | UNDO/REDO, HISTORY/LOG |
| 10 | GIT GUIDE | penjelasan Git/GitHub |
| 11 | TROUBLESHOOT | diagnosis read-only (juga untuk folder lokal) |
| 12 | MISC | tree, grep, hash, backup, sync folder, rclone, ColorNote |

Subperintah CLI: `status scan pull push sync force-sync release release-manager undo-redo action-status doctor
completion init watch notes time diff conflict repos pr issue actions plugins`.

## Struktur kode

Satu modul per menu; lapisan `core` tidak pernah mengimpor UI. Lihat `docs/ARCHITECTURE.md`.

## Tes

```bash
pip install pytest
python -m pytest -q tests
python tools/preflight.py
```

Lisensi: MIT.
