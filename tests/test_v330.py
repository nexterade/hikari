"""3.3.0: trust fix, GitHub About, dashboard order and Ghost Grep reports."""
import json
import re

from hikari import trust
from hikari.core.about import normalize_topic, propose_description, propose_topics
from hikari.core.errors import GitError
from hikari.menus import OPERATIONS
from hikari.menus.misc import grep
from hikari.menus.repository import about
from importlib import import_module

paint_module = import_module("hikari.ui.paint")


def test_about_comes_from_project_docs(tmp_path):
    (tmp_path / "README.md").write_text(
        "# Orbit Sync\n\nOrbit Sync mirrors photo albums between Android phones.\n\nTopics: photos, backup\n",
        encoding="utf-8")
    (tmp_path / "main.kt").write_text("fun main() {}\n", encoding="utf-8")
    assert propose_description(tmp_path) == ("Orbit Sync mirrors photo albums between Android phones.", "README")
    chosen = {t.name for t in propose_topics(tmp_path) if t.selected}
    assert {"photos", "backup", "kotlin", "orbit", "android"} <= chosen
    assert normalize_topic("C++ Tools!") == "c-tools"


def test_update_about_applies_only_the_diff(repo, feed, monkeypatch, capsys):
    repo.run("remote", "add", "origin", "git@github.com:me/demo.git")
    calls = []

    def fake_gh(*args):
        calls.append(args)
        return json.dumps({"description": "old", "repositoryTopics": [{"name": "stale"}]}) if args[1] == "view" else ""

    monkeypatch.setattr(repo, "run_gh", fake_gh)
    feed(["New words", "1 +fresh", "", "y"])
    about.update_about(repo)
    edit = calls[-1]
    assert edit[:3] == ("repo", "edit", "me/demo") and "New words" in edit
    assert "fresh" in edit[edit.index("--add-topic") + 1].split(",")
    assert edit[edit.index("--remove-topic") + 1] == "stale"
    out = capsys.readouterr().out
    assert "BEFORE" in out and "AFTER" in out


def test_update_about_cancel_changes_nothing(repo, feed, monkeypatch):
    repo.run("remote", "add", "origin", "https://github.com/me/demo")
    calls = []
    monkeypatch.setattr(repo, "run_gh", lambda *a: calls.append(a) or '{"description":"","repositoryTopics":null}')
    feed(["Text", "", "n"])
    about.update_about(repo)
    assert [c[1] for c in calls] == ["view"]


def test_dubious_ownership_is_offered_and_fixed(repo, feed, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")  # CI runners trust every folder in the system config
    monkeypatch.setenv("GIT_TEST_ASSUME_DIFFERENT_OWNER", "1")
    feed(["n"])
    assert trust.ensure_trusted(repo) is False
    assert not (tmp_path / ".gitconfig").exists()
    feed(["y"])
    assert trust.ensure_trusted(repo) is True
    assert str(repo.root) in (tmp_path / ".gitconfig").read_text()


def test_other_git_errors_are_not_swallowed(repo, monkeypatch):
    def boom(*a, **k):
        raise GitError("fatal: something else")

    monkeypatch.setattr(repo, "run", boom)
    try:
        trust.ensure_trusted(repo)
    except GitError:
        return
    raise AssertionError("expected GitError")


def test_misc_is_last_in_the_main_menu():
    assert [op.label for op in OPERATIONS][-2:] == ["ACTIONS", "MISC"]


def test_ghost_grep_writes_reports_and_masks_secrets(tmp_path, feed, capsys):
    project = tmp_path / "p"
    project.mkdir()
    (project / "a.py").write_text("needle ``` \x1b[2J here\n", encoding="utf-8")
    (project / ".env").write_text("TOKEN=needle-value\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    feed(["needle", "n", "", str(out_dir)])
    grep.ghost_grep(project)
    data = json.loads(next(out_dir.glob("*.json")).read_text(encoding="utf-8"))
    report = next(out_dir.glob("*.md")).read_text(encoding="utf-8")
    assert data["files_found"] == 2 and data["total_matches"] == 2
    assert "needle-value" not in report + json.dumps(data) and "````text" in report
    assert "\x1b" not in data["files"][1]["matches"][0]["text"]
    assert re.search(r"FILES FOUND.*\(2\)", capsys.readouterr().out)


def test_running_prose_never_becomes_a_topic(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\ndescription = "Git console"\n', encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "# Demo\n\nDibangun ulang dari awal dengan riwayat di luar repo.\n" + "\nhost key host key" * 9,
        encoding="utf-8")
    assert [t.name for t in propose_topics(tmp_path)] == ["git", "console", "demo"]


def test_manual_topics_accept_spaces_and_hashes(feed):
    feed(["nexterade hikari open-source", "#hikari #git#javascript, #portofolio-pages", ""])
    assert about.choose_topics([], []) == [
        "nexterade", "hikari", "open-source", "git", "javascript", "portofolio-pages"]


def test_every_source_language_is_suggested(tmp_path):
    for name in ("a.py", "b.py", "c.py", "d.py", "e.py", "f.py", "g.py", "h.py", "i.py", "j.py", "k.py",
                 "run.sh", "style.css", "Main.java"):
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    assert {"python", "shell", "css", "java"} <= {t.name for t in propose_topics(tmp_path) if t.selected}


def test_painter_never_changes_the_text(monkeypatch):
    from hikari.ui import paint, strip_ansi
    monkeypatch.setattr(paint_module, "color_enabled", lambda: True)
    monkeypatch.setattr("hikari.ui.term.color_enabled", lambda: True)
    for text in ("PROJECT STATUS\n" + "=" * 20, "  Working tree  DIRTY (3 changed path(s))", "  [1] Summary   [2] Logs",
                 "  Commit + push? [y/N] ", "✓ Synced 4 file(s).", "  • 8b6fdab feat: +12 -3 v3.4.0", "  Tag : v1.0.0", ""):
        assert strip_ansi(paint(text)) == text
    assert "\x1b" in paint("  [1] Yes")


def test_progress_hook_wraps_slow_calls_only(repo, monkeypatch):
    from contextlib import contextmanager
    from hikari.core import progress
    seen = []

    @contextmanager
    def fake(label):
        seen.append(label)
        yield

    monkeypatch.setattr(progress, "_factory", fake)
    repo.run("status")
    repo.run("fetch", "--all")
    assert seen == ["Fetching origin"]


def test_push_report_lists_commits_and_hides_credentials(repo, tmp_path, feed, capsys):
    from hikari.core.report import safe_url, status_detail_text
    from hikari.menus.push import push_interactive
    bare = tmp_path / "origin.git"
    repo.run("init", "--bare", "-q", str(bare))
    repo.run("remote", "add", "origin", str(bare))
    push_interactive(repo)
    out = capsys.readouterr().out
    assert "PUSH PLAN" in out and "PUSH REPORT" in out and "initial" in out
    assert safe_url("https://user:token@github.com/a/b") == "https://github.com/a/b"
    assert "RECENT COMMITS" in status_detail_text(repo)
