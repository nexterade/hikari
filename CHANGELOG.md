# Changelog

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
