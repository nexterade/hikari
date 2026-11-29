"""Menus 3-5: PULL, PUSH, SYNC (including FORCE SYNC)."""
import pytest

from conftest import git
from hikari.core.errors import GitError
from hikari.menus import pull, push, sync


@pytest.fixture
def with_remote(make_repo, tmp_path_factory):
    repo = make_repo()
    remote = tmp_path_factory.mktemp("remote") / "origin.git"
    git(repo.root, "init", "--bare", "-q", str(remote))
    git(repo.root, "remote", "add", "origin", str(remote))
    branch = repo.branch()
    git(repo.root, "push", "-u", "-q", "origin", branch)
    return repo, remote


def commit_file(repo, name="x.txt", text="x\n", msg="add x"):
    (repo.root / name).write_text(text, encoding="utf-8")
    git(repo.root, "add", "-A")
    git(repo.root, "commit", "-qm", msg)


def test_pull_reports_up_to_date(with_remote, capsys):
    repo, _ = with_remote
    pull.run(repo)
    assert "Repository is up to date." in capsys.readouterr().out


def test_pull_fast_forwards_remote_commits(with_remote, tmp_path, capsys):
    repo, remote = with_remote
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(remote), str(other))
    git(other, "config", "user.email", "o@example.invalid"); git(other, "config", "user.name", "O")
    (other / "from_other.txt").write_text("hi\n", encoding="utf-8")
    git(other, "add", "-A"); git(other, "commit", "-qm", "other work"); git(other, "push", "-q")
    pull.run(repo)
    assert (repo.root / "from_other.txt").exists()


def test_push_clean_tree_publishes_commits(with_remote, capsys):
    repo, remote = with_remote
    commit_file(repo)
    push.push_interactive(repo)
    assert "Local commits pushed to remote" in capsys.readouterr().out
    assert git(remote, "log", "-1", "--format=%s") == "add x"


def test_push_without_remote_is_refused_politely(repo, capsys):
    push.push_interactive(repo)
    assert "No remote configured" in capsys.readouterr().out


def test_push_dirty_tree_cancel_changes_nothing(with_remote, feed, capsys):
    repo, remote = with_remote
    (repo.root / "README.md").write_text("dirty\n", encoding="utf-8")
    feed(["0"])
    push.push_interactive(repo)
    assert "Push cancelled" in capsys.readouterr().out
    assert repo.status_porcelain() != ""


def test_push_dirty_tree_existing_commits_only(with_remote, feed, capsys):
    repo, remote = with_remote
    commit_file(repo)
    (repo.root / "README.md").write_text("dirty\n", encoding="utf-8")
    feed(["2"])
    push.push_interactive(repo)
    assert git(remote, "log", "-1", "--format=%s") == "add x"
    assert repo.status_porcelain() != ""


def test_push_commit_and_push_uses_typed_message(with_remote, feed):
    repo, remote = with_remote
    (repo.root / "README.md").write_text("dirty\n", encoding="utf-8")
    feed(["1", "docs: tweak readme", "y"])
    push.push_interactive(repo)
    assert git(remote, "log", "-1", "--format=%s") == "docs: tweak readme"
    assert repo.status_porcelain() == ""


def test_push_commit_and_push_declined_leaves_tree_dirty(with_remote, feed, capsys):
    repo, remote = with_remote
    (repo.root / "README.md").write_text("dirty\n", encoding="utf-8")
    feed(["1", "msg", "n"])
    push.push_interactive(repo)
    assert "No changes were committed or uploaded" in capsys.readouterr().out
    assert repo.status_porcelain() != ""


def test_push_commit_message_defaults_to_smart_suggestion(with_remote, feed):
    repo, remote = with_remote
    (repo.root / "README.md").write_text("dirty\n", encoding="utf-8")
    feed(["1", "", "y"])
    push.push_interactive(repo)
    assert git(remote, "log", "-1", "--format=%s") != "initial"


def test_sync_without_changes_pulls(with_remote, capsys):
    repo, _ = with_remote
    sync.sync(repo)
    assert "Repository synchronized. Working tree is clean." in capsys.readouterr().out


def test_sync_without_remote_commits_locally_only(repo, feed, monkeypatch, capsys):
    (repo.root / "README.md").write_text("after\n", encoding="utf-8")
    monkeypatch.setattr(sync, "confirm", lambda *a: True)
    feed(["local sync"])
    sync.sync(repo)
    assert git(repo.root, "log", "-1", "--format=%s") == "local sync"
    assert "no remote configured" in capsys.readouterr().out


def test_sync_decline_changes_nothing(repo, monkeypatch, capsys):
    (repo.root / "README.md").write_text("after\n", encoding="utf-8")
    monkeypatch.setattr(sync, "confirm", lambda *a: False)
    sync.sync(repo)
    assert "Sync cancelled" in capsys.readouterr().out
    assert repo.status_porcelain() != ""


def test_sync_yes_flag_skips_confirmation(with_remote, feed):
    repo, remote = with_remote
    (repo.root / "README.md").write_text("after\n", encoding="utf-8")
    feed(["sync msg"])
    sync.sync(repo, yes=True)
    assert git(remote, "log", "-1", "--format=%s") == "sync msg"


def test_sync_hub_back_and_unknown(repo, feed, capsys):
    feed(["0", "7"])
    sync.sync_hub(repo)
    sync.sync_hub(repo)
    assert "Unknown choice" in capsys.readouterr().out


def test_force_sync_declined_keeps_local_work(with_remote, monkeypatch, capsys):
    repo, _ = with_remote
    (repo.root / "scratch.txt").write_text("keep me\n", encoding="utf-8")
    monkeypatch.setattr(sync, "confirm", lambda *a: False)
    sync.force_sync(repo)
    assert (repo.root / "scratch.txt").exists()
    assert "Force sync cancelled" in capsys.readouterr().out


def test_force_sync_confirmed_resets_to_origin(with_remote, monkeypatch):
    repo, remote = with_remote
    commit_file(repo, "local_only.txt")
    (repo.root / "scratch.txt").write_text("gone\n", encoding="utf-8")
    monkeypatch.setattr(sync, "confirm", lambda *a: True)
    sync.force_sync(repo)
    assert not (repo.root / "local_only.txt").exists() and not (repo.root / "scratch.txt").exists()


def test_force_sync_hub_option_two_asks_before_acting(with_remote, feed, capsys):
    repo, _ = with_remote
    (repo.root / "scratch.txt").write_text("x", encoding="utf-8")
    feed(["2", "n"])
    sync.sync_hub(repo)
    assert "HIGH RISK" in capsys.readouterr().out and (repo.root / "scratch.txt").exists()
