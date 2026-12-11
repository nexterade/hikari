import pytest

from hikari import wizard
from hikari.core.errors import GitError
from hikari.core.history import read_actions
from hikari.core.repo import GitRepo


def statuses(project):
    return [(r["action"], r["status"]) for r in read_actions(project.root)]


def test_wizard_exits_immediately(local_project, feed, capsys):
    feed(["0"])
    wizard.run_wizard(local_project)
    assert "credentials stay external" in capsys.readouterr().out
    assert read_actions(local_project.root) == []


def test_status_flow_is_recorded_and_returns_to_menu(repo, feed, capsys):
    feed(["1", "", "0"])
    wizard.run_wizard(repo)
    out = capsys.readouterr().out
    assert "PROJECT STATUS" in out and "RECENT ACTIONS" in out
    assert statuses(repo) == [("STATUS", "STARTED"), ("STATUS", "SUCCESS")]


def test_scan_works_in_local_mode(local_project, feed, capsys):
    feed(["2", "", "0"])
    wizard.run_wizard(local_project)
    assert "LOCAL FILE SCAN" in capsys.readouterr().out
    assert statuses(local_project)[-1] == ("SCAN", "SUCCESS")


def test_cancelled_hub_is_recorded_as_cancelled(repo, feed, capsys):
    feed(["6", "0", "", "0"])
    wizard.run_wizard(repo)
    assert statuses(repo)[-1] == ("RELEASE", "CANCELLED")


def test_silent_flow_gets_default_summary(repo, feed, capsys):
    feed(["8", "0", "", "0"])  # no .gitignore yet → [0] Skip
    wizard.run_wizard(repo)
    assert statuses(repo)[-1][0] == ".GITIGNORE"


def test_git_error_inside_a_flow_is_reported_and_recorded(repo, feed, capsys, monkeypatch):
    def boom(project):
        raise GitError("simulated failure")
    monkeypatch.setattr("hikari.menus.scan.run", boom)
    monkeypatch.setitem(wizard.BY_KEY, "2", wizard.BY_KEY["2"].__class__(**{**wizard.BY_KEY["2"].__dict__, "run": boom}))
    feed(["2", "", "0"])
    wizard.run_wizard(repo)
    assert "✗ simulated failure" in capsys.readouterr().out
    assert statuses(repo)[-1] == ("SCAN", "FAILED")


def test_unexpected_exception_is_recorded_then_propagates(repo, feed, monkeypatch):
    def boom(project):
        raise RuntimeError("kaboom")
    monkeypatch.setitem(wizard.BY_KEY, "2", wizard.BY_KEY["2"].__class__(**{**wizard.BY_KEY["2"].__dict__, "run": boom}))
    feed(["2"])
    with pytest.raises(RuntimeError):
        wizard.run_wizard(repo)
    assert statuses(repo)[-1] == ("SCAN", "FAILED")
    assert "RuntimeError" in read_actions(repo.root)[-1]["detail"]


def test_repository_init_turns_local_project_into_git(local_project, feed, capsys):
    # [7] REPOSITORY → [1] init → confirm y → .gitignore prompt: skip(0) → ENTER → menu continues in git mode → STATUS → exit
    feed(["7", "1", "y", "0", "", "1", "", "0"])
    wizard.run_wizard(local_project)
    out = capsys.readouterr().out
    assert (local_project.root / ".git").exists()
    assert "Git branch" in out


def test_blocked_flow_when_git_is_missing(local_project, feed, capsys):
    # The dashboard normally gates these; run_operation is the defensive second line.
    project = wizard.run_operation(local_project, "5")
    assert project is local_project
    assert statuses(local_project)[-1] == ("SYNC", "BLOCKED")


def test_target_context_reports_version(make_repo):
    repo = make_repo({"VERSION": "1.2.3\n"})
    ctx = wizard._target_context(repo)
    assert ctx["version"] == "v1.2.3" and ctx["branch"] in {"master", "main"}
