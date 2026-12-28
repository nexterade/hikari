"""Regression tests for the 3.0.0 audit fixes (secrets, backups, force-sync, sync, versions)."""
import builtins
import os

import pytest

from conftest import git
from hikari.cli.handlers import write_release_notes
from hikari.core.errors import GitError
from hikari.core.repo import GitRepo
from hikari.core.secrets import is_secret_name, secret_changes
from hikari.core.toml_lite import load_project
from hikari.core.versioning import detect_local_version
from hikari.menus import push
from hikari.menus.misc import backup
from hikari.menus.release import attachments, release_interactive
from hikari.menus.sync import force_sync, sync


@pytest.fixture
def pair(make_repo, tmp_path):
    repo = make_repo()
    bare = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", repo.branch(), str(bare))
    git(repo.root, "remote", "add", "origin", str(bare))
    git(repo.root, "push", "-q", "-u", "origin", repo.branch())
    return repo, bare


def commit(root, name, msg):
    (root / name).write_text(msg, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", msg)


def head(where, ref="HEAD"):
    return git(where, "log", "-1", "--format=%s", ref)


def test_secret_names():
    assert all(map(is_secret_name, [".env", "a/.env.local", "x.pem", "id_rsa", "credentials.json"]))
    assert not any(map(is_secret_name, [".env.example", "id_rsa.pub", "environment.py"]))


def test_secret_content_is_detected(repo):
    (repo.root / "cfg.py").write_text("T = 'ghp_" + "a" * 36 + "'\n", encoding="utf-8")
    assert secret_changes(repo) == ["cfg.py"]


def test_release_yes_refuses_secret_attachment(repo, capsys):
    (repo.root / ".gitignore").write_text(".env\n", encoding="utf-8")
    commit(repo.root, "a", "a")
    (repo.root / ".env").write_text("T=1", encoding="utf-8")
    release_interactive(repo, version="v1.0.0", yes=True, attach=[".env"])
    assert not repo.tag_exists("v1.0.0") and "never uploads" in capsys.readouterr().out


def test_sync_yes_never_commits_secrets(pair):
    repo, bare = pair
    (repo.root / ".env").write_text("T=1", encoding="utf-8")
    sync(repo, yes=True)
    assert ".env" not in git(bare, "ls-tree", "--name-only", repo.branch())
    assert head(repo.root) == "initial"


def test_backup_rotation_leaves_other_projects_alone(tmp_path, feed):
    store, app = tmp_path / "store", tmp_path / "app"
    store.mkdir(), app.mkdir(), (app / "x").write_text("1", encoding="utf-8")
    others = ["app-web-20260101-000000.zip", "app-00000000-20260101-000000.zip", "app-20250101-000000.zip"]
    for name in others:
        (store / name).write_text("keep", encoding="utf-8")
    feed(["1", str(store), "1"])
    backup.backup_rotator(app)
    assert set(others) <= {p.name for p in store.iterdir()}


def test_force_sync_keeps_a_backup(pair):
    repo, _ = pair
    commit(repo.root, "work", "unpushed work")
    (repo.root / "draft.txt").write_text("draft", encoding="utf-8")
    force_sync(repo, yes=True)
    assert head(repo.root) == "initial"
    ref = git(repo.root, "for-each-ref", "--format=%(refname)", "refs/hikari/backup")
    assert head(repo.root, ref) == "unpushed work"
    git(repo.root, "stash", "pop")
    assert (repo.root / "draft.txt").read_text(encoding="utf-8") == "draft"


def test_sync_publishes_commits_when_tree_is_clean(pair):
    repo, bare = pair
    commit(repo.root, "f", "local only")
    sync(repo, yes=True)
    assert head(bare, repo.branch()) == "local only"


def _advance_remote(bare, tmp_path, name):
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(bare), str(other))
    git(other, "config", "user.email", "o@example.invalid")
    git(other, "config", "user.name", "o")
    commit(other, name, "remote work")
    git(other, "push", "-q")


def test_sync_rebases_when_behind(pair, tmp_path):
    repo, bare = pair
    _advance_remote(bare, tmp_path, "theirs")
    (repo.root / "mine").write_text("m", encoding="utf-8")
    sync(repo, yes=True)
    assert git(bare, "log", "--format=%s", repo.branch()).splitlines() == ["chore: add mine", "remote work", "initial"]


def test_sync_conflict_aborts_the_rebase(pair, tmp_path):
    repo, bare = pair
    _advance_remote(bare, tmp_path, "same")
    (repo.root / "same").write_text("different", encoding="utf-8")
    with pytest.raises(GitError, match="aborted"):
        sync(repo, yes=True)
    assert not (repo.root / ".git" / "rebase-merge").exists() and (repo.root / "same").read_text() == "different"


def test_push_sets_upstream(make_repo, tmp_path):
    repo = make_repo()
    git(tmp_path, "init", "-q", "--bare", str(tmp_path / "r.git"))
    git(repo.root, "remote", "add", "origin", str(tmp_path / "r.git"))
    push.push_interactive(repo)
    assert repo.upstream() == f"origin/{repo.branch()}"


def test_detached_head_is_rejected(pair):
    repo, _ = pair
    git(repo.root, "checkout", "-q", "--detach")
    with pytest.raises(GitError, match="detached"):
        repo.push()


def test_release_yes_refuses_unpushed_head(pair, capsys, monkeypatch):
    repo, _ = pair
    monkeypatch.setattr(GitRepo, "github_release_exists", lambda *a: False)
    commit(repo.root, "f", "not pushed")
    release_interactive(repo, version="v1.0.0", yes=True)
    assert not repo.tag_exists("v1.0.0") and "not been pushed" in capsys.readouterr().out


@pytest.mark.parametrize("name,text,expected", [
    ("CHANGELOG.md", "# C\nSee https://keepachangelog.com/en/1.1.0/\n\n## [3.0.0]\n", "v3.0.0"),
    ("README.md", "# app\nNeeds Node 18.19.0\n", None),
    ("README.md", "# app\nVersion: 1.4.2\n", "v1.4.2"),
    ("pyproject.toml", '[build-system]\nrequires=["setuptools>=68.0.0"]\n[project]\nversion = "2.0.0"\n', "v2.0.0"),
])
def test_version_detection(tmp_path, name, text, expected):
    (tmp_path / name).write_text(text, encoding="utf-8")
    assert detect_local_version(tmp_path)[0] == expected


def test_toml_fallback_without_tomllib(tmp_path, monkeypatch):
    from hikari.core import toml_lite
    monkeypatch.setattr(toml_lite, "tomllib", None)
    path = tmp_path / "pyproject.toml"
    path.write_text('[build-system]\nversion = "9.9.9"\n[project]\nname = "demo"\nversion = "1.0.0"\n', encoding="utf-8")
    assert load_project(path) == {"name": "demo", "version": "1.0.0"}


def test_notes_write_refuses_bracketed_duplicate(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [1.0.0] - 2026-01-01\n- old\n", encoding="utf-8")
    with pytest.raises(ValueError):
        write_release_notes(tmp_path, "## v1.0.0\n\n- dup", "v1.0.0")


def test_attachment_with_brackets_in_name(tmp_path):
    path = tmp_path / "app[1].zip"
    path.write_text("x", encoding="utf-8")
    assert attachments.validate_all([path]) == [path.resolve()]
