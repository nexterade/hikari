"""Menus 1, 2, 9, 10, 11: read-only views and conservative recovery."""
from conftest import git
from hikari.core.history import record_action
from hikari.menus import guide, manage, scan, status, troubleshoot
from hikari.menus.manage import history, undo_redo


def test_status_text_for_git_repo(repo):
    record_action(repo.root, "SCAN", "SUCCESS", "done")
    text = status.action_status_text(repo)
    assert "Git mode      enabled" in text and "Working tree  CLEAN" in text
    assert "SUCCESS   | SCAN" in text and "labels/status only" in text


def test_status_text_for_local_project(local_project):
    text = status.action_status_text(local_project)
    assert "local only" in text and "Local files; no Git diff available" in text
    assert "No HIKARI actions recorded" in text


def test_status_text_flags_dirty_tree_and_newest_first(repo):
    (repo.root / "README.md").write_text("x\n", encoding="utf-8")
    record_action(repo.root, "FIRST", "SUCCESS"); record_action(repo.root, "SECOND", "FAILED", "why")
    text = status.action_status_text(repo)
    assert "DIRTY" in text and text.index("SECOND") < text.index("FIRST") and "      why" in text




def test_status_menu_prints_status_and_history(repo, capsys):
    status.run(repo)
    out = capsys.readouterr().out
    assert "PROJECT STATUS" in out and "RECENT ACTIONS" in out and "Git branch" in out


def test_scan_menu_lists_changed_paths(repo, capsys):
    (repo.root / "new.txt").write_text("n\n", encoding="utf-8")
    scan.run(repo)
    assert "?? new.txt" in capsys.readouterr().out


def test_scan_reports_clean_tree(repo, capsys):
    scan.run(repo)
    assert "No tracked or untracked changes detected" in capsys.readouterr().out


def test_guide_mentions_every_menu_concept(capsys):
    text = guide.git_guide_text()
    for word in ("Repository", "Commit", "Push", "Pull Request", "FORCE SYNC", "UNDO / REDO", "gh tool"):
        assert word in text
    guide.run(None)
    assert "GIT GUIDE" in capsys.readouterr().out


def test_troubleshoot_clean_repo_without_remote(repo, capsys):
    troubleshoot.run(repo)
    out = capsys.readouterr().out
    assert "Working tree is clean" in out and "No remote configured" in out and "read-only" in out


def test_troubleshoot_reports_dirty_tree(repo, capsys):
    (repo.root / "README.md").write_text("x\n", encoding="utf-8")
    troubleshoot.troubleshoot(repo)
    assert "uncommitted changes" in capsys.readouterr().out


def test_troubleshoot_local_project_diagnosis(local_project, capsys):
    troubleshoot.run(local_project)
    out = capsys.readouterr().out
    assert "LOCAL PROJECT DIAGNOSIS" in out and "Writable" in out


def test_history_log_shows_commits_and_tags(repo, capsys):
    git(repo.root, "tag", "v0.1.0")
    history.history_log(repo)
    out = capsys.readouterr().out
    assert "initial" in out and "v0.1.0" in out and "Upstream: not configured" in out


def test_manage_hub_requires_git_and_handles_back(local_project, repo, feed, capsys):
    feed(["0", "1", "9", "2"])
    manage.manage_hub(local_project)          # back
    manage.manage_hub(local_project)          # needs git
    manage.manage_hub(repo)                   # unknown
    manage.manage_hub(repo)                   # history
    out = capsys.readouterr().out
    assert "MANAGE actions require Git" in out and "Unknown choice" in out and "Recent commits" in out


def commit(repo, name, text="x\n", msg=None):
    (repo.root / name).write_text(text, encoding="utf-8")
    git(repo.root, "add", "-A"); git(repo.root, "commit", "-qm", msg or f"add {name}")


def test_undo_creates_revert_commit_and_keeps_history(repo, feed, monkeypatch):
    commit(repo, "a.txt")
    monkeypatch.setattr(undo_redo, "confirm", lambda *a: True)
    feed(["1"])
    undo_redo.undo_redo_manager(repo)
    assert git(repo.root, "log", "-1", "--format=%s").startswith('Revert "add a.txt"')
    assert not (repo.root / "a.txt").exists() and git(repo.root, "rev-list", "--count", "HEAD") == "3"


def test_undo_declined_changes_nothing(repo, feed, monkeypatch):
    commit(repo, "a.txt")
    monkeypatch.setattr(undo_redo, "confirm", lambda *a: False)
    feed(["1"])
    undo_redo.undo_redo_manager(repo)
    assert (repo.root / "a.txt").exists()


def test_undo_requires_clean_tree(repo):
    commit(repo, "a.txt")
    (repo.root / "a.txt").write_text("dirty\n", encoding="utf-8")
    try:
        repo.undo_last_commit()
    except Exception as exc:
        assert "clean working tree" in str(exc)
    else:
        raise AssertionError("undo must refuse a dirty tree")


def test_redo_only_after_a_revert(repo, feed, monkeypatch, capsys):
    commit(repo, "a.txt")
    feed(["2"])
    undo_redo.undo_redo_manager(repo)
    assert "Redo is available only when HEAD is the undo/revert commit" in capsys.readouterr().out
    repo.undo_last_commit()
    monkeypatch.setattr(undo_redo, "confirm", lambda *a: True)
    feed(["2"])
    undo_redo.undo_redo_manager(repo)
    assert (repo.root / "a.txt").exists()


def test_restore_one_unstaged_file(repo, feed, monkeypatch):
    (repo.root / "README.md").write_text("edited\n", encoding="utf-8")
    monkeypatch.setattr(undo_redo, "confirm", lambda *a: True)
    feed(["3", "README.md"])
    undo_redo.undo_redo_manager(repo)
    assert (repo.root / "README.md").read_text() == "hello\n"


def test_restore_rejects_paths_outside_candidates(repo, feed, capsys):
    (repo.root / "README.md").write_text("edited\n", encoding="utf-8")
    feed(["3", "../etc/passwd"])
    undo_redo.undo_redo_manager(repo)
    assert "not in the listed restore candidates" in capsys.readouterr().out
    assert (repo.root / "README.md").read_text() == "edited\n"


def test_restore_refuses_traversal_at_core_level(repo):
    try:
        repo.restore_tracked_worktree_file("../x")
    except Exception as exc:
        assert "unsafe" in str(exc)
    else:
        raise AssertionError("traversal must be refused")


def test_undo_menu_back_and_unknown(repo, feed, capsys):
    feed(["0", "x"])
    undo_redo.undo_redo_manager(repo); undo_redo.undo_redo_manager(repo)
    assert "Unknown choice" in capsys.readouterr().out
