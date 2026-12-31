# Changelog

## [3.8.0] - 2026-12-31

### Changed
- Terminal colors now use the HFCP "Hikari Green" palette: green for brand, headings and keys, amber for warnings, pink for errors and removals, blue for numbers.
- 24-bit color is used when the terminal reports it, with 256-color and 16-color fallbacks.
- HIKARI ./SSH 2.1.3 uses the same palette.
- README screenshots regenerated.

## [3.7.0] - 2026-12-31

### Added
- Automatic retry with backoff for Git and GitHub network calls, rclone, the SSH manager and the GUI. Set `HIKARI_RETRY` to change the number of attempts (default 5, `1` turns it off).
- Local Git commands wait and retry when another process holds a Git lock.
- Creating a repository checks the name first, so a dropped connection is verified on GitHub instead of creating or claiming the wrong repository.

### Changed
- Running, re-running and cancelling workflows are repeated only when the request never left the device.
- HIKARI ./SSH 2.1.2: retries the connection and the OpenSSH installation.

## [3.6.0] - 2026-12-30

### Added
- History report in Markdown and JSON with before/after for each action, merged on every run (MANAGE > 3, `hikari history`).
- SCAN lists added, changed, deleted and untracked files by number and shows the details of the chosen one.

### Changed
- HIKARI-SSH.md is now in English.
- CI uses actions/checkout@v5 and actions/setup-python@v6.

### Fixed
- The test suite failed on GitHub Actions because the runner trusts every folder; the ownership test now ignores the system Git config.

## [3.5.0] - 2026-12-30

### Added
- One color style across the menus: cyan labels, magenta numbers and choices, bright values, dim notes.
- Progress animation with elapsed time for Git network and GitHub calls, plus tree, hash compare, copy and restore.
- Push plan and push report: commits, changed files, range, duration and a compare link.
- Status report: recent commits, changed files with line counts, stashes and latest tag.
- English README with screenshots, and `tools/screenshots.py` to regenerate them.

### Changed
- Dashboard columns are aligned and a dirty working tree is shown in magenta.
- Credentials embedded in a remote URL are hidden in the push report.
- ARCHITECTURE and SECURITY docs are now in English.

## [3.4.0] - 2026-12-30

### Added
- GitHub About: type or paste your own topics, separated by spaces, commas or `#`.
- GitHub About: every source language found in the project is suggested, including HTML and CSS.

### Changed
- MISC menu: new icons, aligned columns, bright tool names, dim descriptions.
- Removed the kanji mark from the banner.

## [3.3.1] - 2026-12-30

### Fixed
- GitHub About no longer suggests ordinary words from README paragraphs or frequent words from the docs as topics.

## [3.3.0] - 2026-12-30

### Added
- GitHub About (REPOSITORY > 3, or `hikari about`): description and topics read from the project's docs and files, a topic checklist, a before/after report, and confirmation before anything changes.
- "Dubious ownership" errors now offer to run the `safe.directory` fix inside HIKARI and continue.
- Ghost Grep saves `.json` and `.md` reports (lines from secret-like files are masked).

### Changed
- Dashboard: operation names are brighter than their descriptions.
- MISC moved to the bottom of the main menu: ACTIONS is now 12 and MISC is 13.
- Ghost Grep groups results per file with highlighted matches and a file list.
- Creating a repository now uses the new About review; no template description or fallback topic is invented.

## [3.2.0] - 2026-12-28

### Ditambahkan
- Getaran saat tombol ditekan (GUI dan APK), bisa diatur: off / on / strong.

### Diperbaiki
- APK: engine berhenti dengan `unrecognized arguments: <uid>` di SukiSU/KernelSU. User `su` kini ditulis sebelum `-c`.

## [3.1.1] - 2026-12-28

### Diperbaiki
- APK: root tidak terdeteksi karena folder Termux tersembunyi di mount namespace app. `su` kini dipanggil dengan `-M`, dan pesan gagal menampilkan jawaban asli `su`.
- GUI `# root`: memakai `su -M` bila didukung, dan mencari `/system/bin/su` bila `su` tidak ada di PATH.

## [3.1.0] - 2026-12-28

### Ditambahkan
- `hikari gui`: tampilan web bertema terminal (green/amber/lime/ocean) di `127.0.0.1` dengan token per sesi: pilih folder proyek, file manager + viewer/editor, tombol perintah Git/GitHub, tombol custom, dan akses root opsional.
- APK Android **HikariGit** (`android/`, workflow **apk**): membungkus `hikari gui` memakai python/git/gh milik Termux lewat root.

### Catatan
- APK belum diuji di HP sungguhan.

## [3.0.0] - 2026-12-28

### Diubah
- Nama baru: **HIKARI ./GIT** (paket `hikari-git`; perintah `hikari` dan folder `~/.hikari` tetap).
- `hikari release` tanpa `patch|minor|major` sekarang menampilkan menu, tidak otomatis menaikkan patch.
- `sync --yes` tidak bertanya apa pun; pesan commit memakai saran otomatis.

### Ditambahkan
- Menu 13 **ACTIONS** (run, log gagal, re-run, cancel, jalankan workflow, unduh artifact) dan subperintah `hikari actions`.
- Info proyek di dashboard, STATUS, dan `status --json`: status, update terakhir, file berubah, ukuran, rilis terbaru.
- Deteksi file rahasia (nama dan isi) sebelum SYNC/PUSH.
- `docs/SECURITY.md`.

### Diperbaiki
- `--attach` memeriksa file rahasia; `--yes` menolaknya.
- Backup Rotator tidak lagi menghapus backup proyek lain.
- FORCE SYNC membuat cadangan (ref + stash) dan menampilkan yang akan hilang.
- SYNC mendorong commit yang tertunda, rebase bila tertinggal, batal aman bila konflik.
- PUSH memasang upstream; detached HEAD ditolak; RELEASE tidak melewati HEAD yang belum di-push.
- Deteksi versi tidak lagi mengambil angka sembarang dari README/CHANGELOG; `pyproject.toml` terbaca di Python 3.10.
- `release notes --write`, lampiran bernama `app[1].zip`, `issue create`, `pr create --base`, Ctrl+C/EOF, completion, pemasangan kunci SSH di VPS.
- CI menjalankan seluruh tes (pytest) dan preflight yang benar.

## [2.2.2] - 2026-12-11

### Ditambahkan
- RELEASE → Create: **resume release**. Jika tag versi itu sudah ada (lokal/remote) tetapi GitHub Release-nya belum terbuat (mis. gagal karena jaringan), HIKARI tidak lagi menolak mentah-mentah: menampilkan status (tag lokal / tag remote / Release), meminta konfirmasi, lalu menyelesaikan sisanya (push tag bila belum ada + buat Release + lampiran) tanpa membuat ulang atau memindahkan tag. Gagal push tag kini juga ditangani dengan pesan dan tag lokal dipertahankan.
- Jika Release sudah ada, HIKARI tetap menolak duplikat dan menampilkan perintah `gh release upload` untuk menambah file.

### Diubah
- Mode `--yes` tidak pernah me-resume otomatis (butuh konfirmasi interaktif).

## [2.2.1] - 2026-12-11

### Diperbaiki
- RELEASE: bila GitHub Release gagal karena jaringan (TLS handshake timeout, 502/503/504, dll.), HIKARI mencoba ulang otomatis 3×. Bila tetap gagal, notes disimpan ke `~/.hikari/release-notes/` dan perintah pemulihan lengkap (path proyek, notes, dan file lampiran sudah terisi) ditampilkan, plus pilihan **Retry now** tanpa membuat tag ulang. Retry yang menemukan Release sudah ada hanya mengunggah file lampiran (`--clobber`).
- Pesan "verified by gh" kini benar-benar memverifikasi Release lewat `gh`.

### Diubah
- Contoh path pada prompt attachment: `hasil/zip/*.zip`.

## [2.2.0] - 2026-12-11

### Ditambahkan
- RELEASE → Create: langkah **Attachments** setelah release notes. Lampirkan file lain (mis. `.ipk`, `.zip`) sebagai aset GitHub Release: tambah (path relatif ke proyek, mendukung pola seperti `hasil/ipk/*.ipk`), hapus, atau kosongkan daftar. Opsi CLI `hikari release --attach FILE` (bisa diulang) untuk mode `--yes`.
  - Validasi sebelum tag dibuat: file harus ada, tidak kosong, ≤ 2 GB, nama unik, tanpa `#`. File mirip kunci/kredensial (`.env`, `*.pem`, `id_*`) butuh konfirmasi tambahan.
  - Jika pembuatan GitHub Release gagal setelah tag terkirim, HIKARI menampilkan perintah pemulihan (`gh release create/upload`) alih-alih crash.
- MISC [7] **HIKARI ./SSH**: pengelola koneksi SSH (OpenWrt/router/VPS) v2.1.0 dibundel di `resources/hikari-ssh.sh` dan dijalankan dari menu MISC. Dokumentasi: `docs/HIKARI-SSH.md`.

### Dihapus
- MISC ColorNote Exporter (sudah tidak relevan). Slot menu 7 kini dipakai HIKARI ./SSH.

## [2.1.0] - 2026-11-29

### Diubah
- Menu RELEASE → Create: pilihan "Quick (versi berikutnya)" dan "Force" diganti "Release current version" (versi yang sudah tertulis di proyek) dan "Custom version". Rilis tidak lagi menyarankan versi masa depan.
- Daftar "CHANGED PATHS" (SCAN, PUSH, SYNC) memakai ikon (✎ ubah, ＋ baru, ✖ hapus, ✦ untracked, ➜ rename, ⚠ konflik) alih-alih kode M/A/D/??; ringkasan menambah baris Untracked.

### Diperbaiki
- Pencocokan judul changelog lebih toleran (`## [2.1.0] - tgl`, `## v2.1.0`, `## 2.1.0 (tgl)`); `-dev` dan `2.1.01` tetap tidak cocok. Saat entri tidak ketemu, HIKARI menampilkan file yang dicek dan judul `## ` di dalamnya.

## [2.0.0] - 2026-11-29

### Ditambahkan
- Penulisan ulang total hikari-lab dengan perilaku setara 0.9.1 dan struktur modular:
  `core/` (model Git/lokal, versi, rilis, commit message), `ui/` (tema, banner, dashboard),
  `menus/` (satu modul per menu, tiap menu mengekspor `OPERATION`), `cli/` (grammar + handler per subperintah).
- `tools/preflight.py` dan `tests/test_structure.py` untuk menjaga struktur (batas ukuran modul, arah impor).
- `GitRepo.upstream()` dan `GitRepo.ahead_behind()` menggantikan perintah git berulang.
- ±275 tes, kini per modul.

### Diubah
- Satu tema warna (`ui/theme.py`) menggantikan tiga definisi palet.
- Gating menu dideklaratif (`needs_git`, `needs_remote`) dan alur dashboard satu fungsi (`wizard.run_operation`).
- Backup Rotator memakai `HIKARI_HOME` (sama dengan `doctor`).

### Diperbaiki
- Menu 11 TROUBLESHOOT kini bisa dipakai di Local Mode (sebelumnya terblokir meski didokumentasikan).
- Dua impor hilang yang hanya muncul saat jalur tertentu dijalankan diganti dengan impor eksplisit.
- Saran langkah berikutnya tidak lagi menyuruh push saat status upstream tak diketahui.
