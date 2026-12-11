# HIKARI ./SSH

**HIKARI ./SSH** adalah SSH connection manager interaktif untuk Termux. Script ini membantu mengelola beberapa koneksi OpenWrt, router Linux, VPS, dan server SSH lain dari satu menu terminal.

- **Script:** `hikari-ssh.sh`
- **Versi:** `2.1.0`
- **Platform target:** Android + Termux
- **Dependensi:** Bash, OpenSSH (`ssh` dan `ssh-keygen`)

## Fitur

| Menu | Fungsi |
|---|---|
| Add host | Menambahkan profil SSH baru dan opsional membuat key ED25519 |
| Edit host | Mengubah alias, alamat, port, username, dan pengaturan key |
| Connect | Memilih host berdasarkan nomor, lalu membuka sesi SSH interaktif |
| Delete host | Menghapus profil; penghapusan key lokal memerlukan konfirmasi terpisah |
| List hosts | Menampilkan semua profil tersimpan |
| Install / verify SSH key | Memasang public key ke OpenWrt dan menguji autentikasi key-only |
| Test connection | Menguji login SSH dan menampilkan informasi board jika `ubus` tersedia |
| Show config locations | Menampilkan lokasi konfigurasi dan database profil |

## Instalasi

Pastikan Termux berasal dari sumber distribusi yang tepercaya. Perbarui paket dan pasang OpenSSH:

```bash
pkg update && pkg upgrade -y
pkg install bash openssh -y
```

Simpan `hikari-ssh.sh` di direktori yang mudah diakses, misalnya `$HOME`, lalu jalankan:

```bash
chmod +x ~/hikari-ssh.sh
bash ~/hikari-ssh.sh
```

Script menggunakan Bash secara eksplisit. **Jangan jalankan dengan `sh hikari-ssh.sh`**, karena `sh` tidak mendukung sintaks Bash yang digunakan.

## Penggunaan pertama

1. Jalankan `bash ~/hikari-ssh.sh`.
2. Pilih **1) Add host**.
3. Isi alias internal, alamat IP/hostname, port SSH, dan username. Alias hanya disimpan sebagai identitas profil; untuk memilih host pada menu Edit, Connect, Delete, Key Setup, dan Test, cukup masukkan nomor yang tampil di daftar.
4. Pilih apakah ingin membuat atau menggunakan key ED25519. Key dapat diberi passphrase.
5. Pilih **3) Connect** untuk login pertama dan verifikasi host fingerprint.
6. Setelah berhasil login dengan password, pilih **6) Install / verify SSH key** untuk memasang public key.
7. Pilih **7) Test connection** untuk menguji koneksi.

Contoh profil:

```text
Alias    : NEXTER
Host     : 192.168.3.1
Port     : 22
Username : root
```

Setelah profil tersimpan, pilih **Connect** lalu masukkan nomor di depan profil `NEXTER` (misalnya `1`). Tidak perlu mengetik alias lagi saat memilih host.

## Pemilihan host dengan nomor

Semua menu yang meminta host (Edit, Connect, Delete, Install / verify SSH key, dan Test connection) menampilkan daftar bernomor. Masukkan nomor host, bukan alias. Alias tetap dipakai secara internal di database dan SSH config. Nomor mengikuti urutan profil yang tersimpan dan dapat berubah jika profil dihapus.

## Lokasi data

HIKARI ./SSH menyimpan data di lokasi berikut:

```text
~/.config/hikari-ssh/
└── hosts.tsv          # Database profil SSH

~/.ssh/
├── hikari_config      # SSH config yang dibuat otomatis
├── id_ed25519_ALIAS   # Private key (jika dibuat)
└── id_ed25519_ALIAS.pub
```

`hikari_config` dibuat ulang dari database profil oleh aplikasi. Hindari mengedit file tersebut secara manual karena perubahan dapat tertimpa. Database `hosts.tsv` dan konfigurasi SSH dibatasi permission-nya untuk akun Termux.

## Keamanan dan catatan

- Private key tidak dikirim ke router. Hanya file `.pub` yang dipasang.
- Verifikasi fingerprint host saat koneksi pertama. Jangan menerima fingerprint jika identitas perangkat belum dipastikan.
- Penggunaan key-only bergantung pada konfigurasi SSH server. Pada OpenWrt, script mencoba menambahkan public key ke `/etc/dropbear/authorized_keys`; dukungan dan lokasi ini bergantung pada build/konfigurasi Dropbear perangkat.
- Jika pemasangan key gagal, koneksi password tetap dapat digunakan selama server mengizinkannya.
- Penghapusan profil tidak otomatis menghapus key. Aplikasi meminta konfirmasi tambahan sebelum menghapus file key lokal.
- Script tidak mengubah konfigurasi firewall, port SSH, atau layanan Dropbear di router.
- Gunakan hanya pada perangkat dan server yang memang berhak Anda administrasikan.

## Troubleshooting

### `bash: ... [[ : not found` atau error sintaks serupa

Jalankan script dengan Bash, bukan `sh`:

```bash
bash ~/hikari-ssh.sh
```

### Connection refused / timeout

Pastikan HP dan router dapat saling menjangkau, alamat IP dan port benar, layanan SSH/Dropbear aktif, dan firewall mengizinkan koneksi dari jaringan tersebut.

### Permission denied (publickey,password)

Pastikan password benar, public key terpasang di lokasi yang didukung server, dan autentikasi public key diizinkan. Jalankan menu **Install / verify SSH key** lagi setelah memastikan login password berfungsi.

### Melihat konfigurasi SSH

```bash
cat ~/.ssh/hikari_config
```

### Menguji SSH secara manual

```bash
ssh -F ~/.ssh/hikari_config NEXTER
```

## Batasan versi 2.1.0

- Data profil disimpan lokal di Termux; belum ada sinkronisasi antarperangkat.
- Tidak menyediakan SFTP file browser atau terminal multiplexer bawaan.
- Pengujian dilakukan pada level sintaks dan simulasi alur lokal; keberhasilan autentikasi tetap bergantung pada konfigurasi dan jaringan router target.

## Lisensi

Gunakan, modifikasi, dan distribusikan sesuai kebutuhan. Jika dipublikasikan ulang, pertahankan atribusi HIKARI ./SSH dan dokumentasi perubahan.
