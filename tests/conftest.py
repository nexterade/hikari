"""Shared fixtures. Every test gets an isolated HIKARI_HOME and a quiet, color-free terminal."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=True).stdout.strip()


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("hikari-home")
    monkeypatch.setenv("HIKARI_HOME", str(home))
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.delenv("HIKARI_NO_PLUGINS", raising=False)
    return home


@pytest.fixture
def make_repo(tmp_path_factory):
    """Factory: ``make_repo(files={'a.txt': 'x'}, commit=True)`` -> GitRepo."""
    from hikari.core.repo import GitRepo

    def factory(files=None, commit=True, name="proj"):
        root = tmp_path_factory.mktemp(name)
        git(root, "init", "-q")
        git(root, "config", "user.email", "hikari@example.invalid")
        git(root, "config", "user.name", "HIKARI Test")
        for rel, content in (files or {"README.md": "hello\n"}).items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        if commit:
            git(root, "add", "-A")
            git(root, "commit", "-qm", "initial")
        return GitRepo(root)

    return factory


@pytest.fixture
def repo(make_repo):
    return make_repo()


@pytest.fixture
def local_project(tmp_path):
    from hikari.core.local import LocalProject
    (tmp_path / "a.py").write_text("print(1)\n", encoding="utf-8")
    return LocalProject(tmp_path)


@pytest.fixture
def feed(monkeypatch):
    """``feed(["1", "y"])`` scripts successive ``input()`` answers; raises if the script runs out."""
    def install(answers):
        it = iter(answers)

        def fake_input(prompt=""):
            try:
                return next(it)
            except StopIteration:
                raise AssertionError(f"unexpected extra prompt: {prompt!r}") from None

        monkeypatch.setattr("builtins.input", fake_input)
        return it

    return install


@pytest.fixture(autouse=True)
def _no_live_github_lookup(monkeypatch):
    """The repository-name check must never reach the real GitHub from tests."""
    from hikari.core.repo import GitRepo

    monkeypatch.setattr(GitRepo, "github_repo_url", lambda self, name: None)
