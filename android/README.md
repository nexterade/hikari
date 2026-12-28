# APK HikariGit

Tampilan terminal untuk `hikari gui`. Mesinnya python, git, dan gh milik Termux, dijalankan lewat root.

## Pakai
1. Di Termux: `pkg install python git gh` lalu `gh auth login`.
2. Pasang APK. Di SukiSU, izinkan root untuk HikariGit.
3. Untuk tombol `# root` di Files (mis. `/data/adb`), izinkan juga root untuk Termux.
4. Kalau `su` bermasalah: jalankan `hikari gui` di Termux, lalu pilih "connect manually" di app dan tempel alamatnya.

## Build
`android/build.sh` (alat dari apt, tanpa Gradle) atau workflow **apk** di GitHub Actions.

Agar update bisa menimpa versi lama, pakai kunci tetap: secrets `KEYSTORE_BASE64` dan `KEYSTORE_PASSWORD`,
alias key `hikari`.

```bash
keytool -genkeypair -keystore hikari.keystore -alias hikari -keyalg RSA -keysize 2048 -validity 10000
base64 -w0 hikari.keystore
```

Jangan commit file keystore.
