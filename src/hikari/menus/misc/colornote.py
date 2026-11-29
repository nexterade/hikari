"""[7] COLORNOTE EXPORTER: SQLite notes to Markdown + HTML."""
from __future__ import annotations

import html
import sqlite3
from datetime import datetime
from pathlib import Path

from ...tracking import error, success, warning
from ._util import header, quote_ident


def color_note_exporter(root: Path) -> None:
    header("ColorNote Exporter", "SQLite notes → Markdown + HTML")
    raw = input("  ColorNote database path: ").strip()
    db = Path(raw).expanduser().resolve()
    if not db.is_file():
        error("Database tidak ditemukan."); return
    out = Path.home() / ".hikari" / "exports" / "colornote"
    out.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                cols = [r[1] for r in conn.execute(f"PRAGMA table_info({quote_ident(table)})")]
                textcols = [c for c in cols if any(k in c.lower() for k in ("content", "text", "title", "note", "body"))]
                if not textcols: continue
                qtable = quote_ident(table)
                qcols = ','.join(quote_ident(c) for c in textcols)
                for row in conn.execute(f"SELECT {qcols} FROM {qtable}"):
                    vals = [str(v) for v in row if v not in (None, "")]
                    if vals: notes.append("\n".join(vals))
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        error(f"SQLite error: {exc}"); return
    if not notes:
        warning("Tidak ada note text yang bisa diekspor."); return
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    md = out / f"colornote-{stamp}.md"
    hp = out / f"colornote-{stamp}.html"
    md.write_text("# ColorNote Export\n\n" + "\n\n---\n\n".join(notes) + "\n", encoding="utf-8")
    cards = "".join(f"<article><pre>{html.escape(n)}</pre></article>" for n in notes)
    hp.write_text(f"<!doctype html><meta charset='utf-8'><title>ColorNote Export</title><h1>ColorNote Export</h1>{cards}", encoding="utf-8")
    success(f"Exported {len(notes)} note(s).")
    print(f"  Markdown: {md}")
    print(f"  HTML:     {hp}")
