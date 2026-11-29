# Changelog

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
