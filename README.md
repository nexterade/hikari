# HIKARI ./GIT

Konsol Git/GitHub yang aman dan *offline-first* — **dibangun ulang dari awal** dengan struktur modular.
Tampilan dan alur sama dengan hikari-lab 0.9.1: dashboard 13 menu, Local Mode vs Git Mode, aksi berisiko
selalu default **N**, riwayat aksi disimpan di luar repo target. Hanya stdlib, Python ≥ 3.10.

```
▸_ H I K A R I ./GIT // LOCAL WORKSPACE
v2.2.2 · 光 · OFFLINE-FIRST · LOCAL + OPTIONAL GIT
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

## GUI & APK

```bash
hikari gui            # buka alamat yang dicetak di browser HP
```

Server hanya mendengarkan `127.0.0.1` dan memakai token baru tiap dijalankan. Tombol custom menjalankan perintah shell
yang kamu simpan sendiri, jadi perlakukan alamat bertoken itu seperti password. Aplikasi Android ada di
[android/README.md](android/README.md).

## 13 menu

| # | Menu | Fungsi |
|---|------|--------|
| 1 | STATUS | kesehatan proyek + aksi terakhir |
| 2 | SCAN | inventaris file & perubahan |
| 3 | PULL | ambil perubahan remote (fast-forward) |
| 4 | PUSH | publikasi commit, atau commit+push eksplisit |
| 5 | SYNC | sinkron terpandu / FORCE SYNC (risiko tinggi) |
| 6 | RELEASE | buat rilis, kelola tag & GitHub Release |
| 7 | REPOSITORY | init Git lokal, buat/hubungkan GitHub, GitHub About (description & topics) |
| 8 | .GITIGNORE | lihat, validasi, buat, ganti (tidak pernah diam-diam) |
| 9 | MANAGE | UNDO/REDO, HISTORY/LOG |
| 10 | GIT GUIDE | penjelasan Git/GitHub |
| 11 | TROUBLESHOOT | diagnosis read-only (juga untuk folder lokal) |
| 12 | ACTIONS | GitHub Actions: daftar run, log gagal, re-run, cancel, jalankan workflow, unduh artifact |
| 13 | MISC | tree, grep, hash, backup, sync folder, rclone, HIKARI ./SSH |

Butuh `gh` yang sudah login untuk ACTIONS dan info rilis GitHub. Set `HIKARI_OFFLINE=1` agar dashboard tidak
menghubungi GitHub sama sekali.

```bash
hikari actions workflows
hikari actions run build.yml --ref main -f channel=beta
hikari actions download 123456789
```

Pindah dari versi lama: `pip uninstall hikari-lab` lalu `pip install .` (perintah tetap `hikari`, data tetap di `~/.hikari`).

Subperintah CLI: `status scan pull push sync force-sync release release-manager undo-redo action-status doctor
completion init watch notes time diff conflict repos pr issue actions plugins about gui`.

## GitHub About

`hikari about` proposes the repository description and topics from this project's manifests, README, docs and source
files. Review the checklist and the before/after report; nothing changes on GitHub until you confirm. Requires `gh auth login`.

## Struktur kode

Satu modul per menu; lapisan `core` tidak pernah mengimpor UI. Lihat `docs/ARCHITECTURE.md`.

## Tes

```bash
pip install pytest
python -m pytest -q tests
python tools/preflight.py
```

Lisensi: MIT.
