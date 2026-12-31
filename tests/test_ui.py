import re

import pytest

from hikari import ui
from hikari.menus import OPERATIONS
from hikari.ui import header as banner_mod
from hikari.ui import dashboard, term


def lines(capsys):
    return capsys.readouterr().out.splitlines()


def test_banner_matches_hikari_clash_style(capsys):
    ui.banner("2.0.0")
    out = lines(capsys)
    assert out[1] == "▸_ H I K A R I ./GIT // LOCAL WORKSPACE"
    assert out[2].startswith("v2.0.0 · OFFLINE-FIRST")
    assert set(out[3]) == {"─"}


def test_banner_info_block_is_closed_by_rule_and_aligned(capsys):
    ui.banner("2.0.0", [("Project", "demo"), ("Path", "/tmp/demo"), ("Branch", "main")])
    out = lines(capsys)
    body = out[4:7]
    assert body[0].startswith("  Project : demo")
    assert [row.index(":") for row in body] == [body[0].index(":")] * 3
    assert set(out[7]) == {"─"}


def test_banner_info_wraps_long_values(capsys, monkeypatch):
    monkeypatch.setattr(banner_mod, "terminal_width", lambda: 40)
    ui.banner("2.0.0", [("Path", "/very/long/path/" + "x" * 80)])
    out = lines(capsys)
    assert all(len(row) <= 40 for row in out)
    assert any(row.strip().startswith("xxxx") for row in out)


def test_color_is_plain_without_tty_or_with_no_color(monkeypatch):
    assert ui.color("x", "\033[1m") == "x"  # NO_COLOR is set by conftest
    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setattr(term.sys.stdout, "isatty", lambda: True, raising=False)
    monkeypatch.setenv("TERM", "xterm")
    assert ui.color("x", "\033[1m").startswith("\033[1m")


def test_strip_ansi_and_visible_len():
    assert ui.strip_ansi("\033[1mhi\033[0m") == "hi"
    assert ui.visible_len("\033[1mhi\033[0m") == 2


def test_status_lines_use_symbols(capsys):
    ui.success("ok"); ui.warning("careful"); ui.error("bad")
    assert lines(capsys) == ["✓ ok", "⚠ careful", "✗ bad"]


def test_footer_has_no_trailing_rule(capsys):
    ui.footer()
    out = lines(capsys)
    assert out[1].startswith("─") and "credentials stay external" in out[2]
    assert len(out) == 3


def test_confirm_defaults_to_no(feed):
    feed(["", "n", "yes", "Y"])
    assert [ui.confirm("go?") for _ in range(4)] == [False, False, True, True]


def test_spinner_is_silent_when_piped(capsys):
    with ui.spinner("working"):
        pass
    assert capsys.readouterr().out == ""


def make_menu(feed, answers, is_git=True, has_remote=True, snapshot=None):
    feed(answers)
    return ui.menu(OPERATIONS, is_git=is_git, has_remote=has_remote, snapshot=snapshot or {},
                   target_context={"name": "demo", "root": "/tmp/demo", "branch": "main", "remote": ""},
                   version="2.0.0")


def test_dashboard_lists_thirteen_contiguous_operations(feed, capsys):
    assert make_menu(feed, ["0"]) == "0"
    out = capsys.readouterr().out
    keys = [int(k) for k in re.findall(r"▸\s+(\d+)\s{2}[A-Z.]", out)]
    assert sorted(k for k in keys if k) == list(range(1, 14))
    for label in ("STATUS", "SCAN", "PULL", "PUSH", "SYNC", "RELEASE", "REPOSITORY", ".GITIGNORE",
                  "MANAGE", "GIT GUIDE", "TROUBLESHOOT", "MISC", "ACTIONS"):
        assert label in out
    assert "EXIT HIKARI" in out


def test_dashboard_shows_project_in_banner_not_separate_panel(feed, capsys):
    make_menu(feed, ["0"])
    out = capsys.readouterr().out
    assert "Project : demo" in out and "TARGET PROJECT" not in out


@pytest.mark.parametrize("quit_key", ["0", "q", "X"])
def test_dashboard_exit_aliases(feed, quit_key):
    assert make_menu(feed, [quit_key]) == "0"


def test_dashboard_rejects_unknown_choice_then_continues(feed, capsys):
    assert make_menu(feed, ["99", "", "2"]) == "2"
    assert "Choose an operation from 1–13" in capsys.readouterr().out


def test_git_only_operations_are_gated_in_local_mode(feed, capsys):
    result = make_menu(feed, ["3", "", "4", "", "5", "", "6", "", "9", "", "1"], is_git=False, has_remote=False)
    assert result == "1"
    assert capsys.readouterr().out.count("This operation needs Git") == 5


def test_troubleshoot_is_available_in_local_mode(feed):
    assert make_menu(feed, ["11"], is_git=False, has_remote=False) == "11"


def test_pull_and_push_need_a_remote(feed, capsys):
    assert make_menu(feed, ["3", "", "4", "", "2"], is_git=True, has_remote=False) == "2"
    assert capsys.readouterr().out.count("No remote is configured") == 2


def test_dashboard_snapshot_fields_are_shown(feed, capsys):
    make_menu(feed, ["0"], snapshot={"working_tree": "DIRTY", "changes": "2 path(s) · 1 modified · 1 added · 0 deleted · 0 untracked",
                                     "sync": "no upstream configured", "last_commit": "abc feat", "next_step": "Review local changes"})
    out = capsys.readouterr().out
    assert "working_tree" in out and "DIRTY" in out
    assert "1 modified, 1 added" in out and "path(s)" not in out
    assert "⚠ 2 change" in out and "no upstream" in out


def test_narrow_terminal_uses_compact_operation_rows(feed, capsys, monkeypatch):
    monkeypatch.setattr(dashboard, "panel_width", lambda: 40)
    make_menu(feed, ["0"])
    out = capsys.readouterr().out
    assert "Inspect project health" in out


def test_theme_palette_and_semantic_names():
    from hikari.ui import theme
    assert theme.ACCENT == theme.LABEL == theme.GREEN and theme.BRAND == theme.BOLD + theme.GREEN
    assert theme.WARN != theme.DANGER != theme.BRAND and theme.IDENTITY == "◈"
    assert theme._nearest_256((43, 238, 52)) == 47 and theme._nearest_256((167, 167, 167)) == 248


def test_prompts_ask_choice_and_pause(feed):
    feed(["  7 ", ""])
    assert ui.ask_choice() == "7"
    ui.pause()
