"""Menu 12: MISC utilities."""
import hashlib
import pytest

from hikari.menus import misc
from hikari.menus.misc import _util, backup, colornote, grep, hasher, tree


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app.py").write_text("import os\nimport util\nprint('needle here')\n", encoding="utf-8")
    (tmp_path / "util.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "skip.py").write_text("needle\n", encoding="utf-8")
    return tmp_path


def test_helpers():
    assert _util.fmt_size(512) == "512 B" and _util.fmt_size(2048).startswith("2.0")
    with pytest.raises(ValueError):
        _util.validate_dirs(__import__("pathlib").Path("/nonexistent-a"), __import__("pathlib").Path("/nonexistent-b"))
    assert _util.quote_ident('a"b') == '"a""b"'


def test_walk_files_skips_dependency_dirs(project):
    names = {p.name for p in _util.walk_files(project)}
    assert "app.py" in names and "skip.py" not in names


def test_file_digest_matches_hashlib(project):
    assert _util.file_digest(project / "app.py") == hashlib.sha256((project / "app.py").read_bytes()).hexdigest()


def test_hasher_verifies_expected_digest(project, feed, capsys):
    digest = hashlib.sha256((project / "util.py").read_bytes()).hexdigest()
    feed([str(project / "util.py"), digest])
    hasher.file_hasher(project)
    assert digest in capsys.readouterr().out
    feed([str(project / "util.py"), "0" * 64])
    hasher.file_hasher(project)
    assert "mismatch" in capsys.readouterr().out.lower()


def test_ghost_grep_finds_matches_outside_skipped_dirs(project, feed, capsys):
    feed(["needle", "n", ""])
    grep.ghost_grep(project)
    out = capsys.readouterr().out
    assert "app.py" in out and "skip.py" not in out


def test_ghost_grep_regex_mode_and_empty_pattern(project, feed, capsys):
    feed(["n.edle", "y", ""])
    grep.ghost_grep(project)
    assert "app.py" in capsys.readouterr().out
    feed([""])
    grep.ghost_grep(project)


def test_tree_printer_audits_imports(project, capsys):
    tree.tree_printer(project)
    out = capsys.readouterr().out
    assert "app.py" in out and "Imported     : 1" in out and "• app.py" in out and "• util.py" not in out


def test_backup_creates_zip_in_chosen_dir(project, feed, tmp_path_factory, capsys):
    dest = tmp_path_factory.mktemp("bk")
    feed(["1", str(dest), ""])
    backup.backup_rotator(project)
    zips = list(dest.glob("*.zip"))
    assert len(zips) == 1
    import zipfile
    names = zipfile.ZipFile(zips[0]).namelist()
    assert any(n.endswith("app.py") for n in names) and not any("node_modules" in n for n in names)


def test_colornote_missing_database(project, feed, capsys):
    feed([str(project / "missing.db")])
    colornote.color_note_exporter(project)
    assert "Database tidak ditemukan" in capsys.readouterr().out


def test_misc_menu_dispatch_and_errors(project, feed, capsys):
    feed(["9", "", "q"])
    misc.miscellaneous(project)
    assert "Unknown utility" in capsys.readouterr().out


def test_misc_menu_reports_tool_errors_without_crashing(project, feed, capsys):
    feed(["7", str(project / "none.db"), "", "q"])
    misc.miscellaneous(project)
    assert "✗" in capsys.readouterr().out


def test_misc_lists_seven_tools():
    assert sorted(misc.TOOLS) == list("1234567")
