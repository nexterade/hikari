# Arsitektur v2

```
src/hikari/
  core/        model & logika tanpa UI: repo.py (GitRepo), local.py (LocalProject), release.py,
               commit_message.py, history.py, versioning.py, porcelain.py, fsutil.py, gitignore.py ...
  ui/          theme.py (satu palet), term.py, header.py (banner), dashboard.py, messages.py, prompts.py
  menus/       base.py (Operation) + satu modul/paket per menu; __init__.py = registri 13 menu
  gui/         server loopback + API + file manager; web/ = tampilan. APK (android/) hanya membungkusnya
  cli/         grammar.py (argparse), handlers.py (satu fungsi per subperintah), statusjson.py
  commands/    modul subperintah kecil (notes, time, diff, repos, github, doctor ...)
  tracking.py  success/warning/error yang sekaligus mencatat hasil aksi dashboard
  wizard.py    loop dashboard + run_operation (pelacakan hasil, penanganan error)
  snapshot.py  ringkasan read-only untuk dashboard
```

## Aturan arah impor
`core` ← `ui` ← `tracking` ← `menus` ← `wizard`/`cli`. `core` tidak boleh mengimpor `ui`, `menus`, `tracking`,
`cli`, `wizard` (dijaga `tests/test_structure.py`).

## Menambah menu
1. Buat modul di `menus/` dengan `run(project) -> project` dan `OPERATION = Operation(key, label, desc, tracked, run, ...)`.
2. Daftarkan di `menus/__init__.py`. Dashboard, gating, pelacakan riwayat otomatis mengikuti.
3. Tambahkan tes di `tests/`.

## Hasil aksi
Setiap aksi dashboard berakhir `SUCCESS | FAILED | CANCELLED | BLOCKED`, disimpan (label + status saja) di
`$HIKARI_HOME/action-status/<hash>.json`, 30 entri terakhir, tidak pernah di dalam repo target.
