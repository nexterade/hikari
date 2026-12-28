"""Project info rows and the ACTIONS menu (gh is faked)."""
import json

from conftest import git
from hikari.core.info import age, info_lines, project_info
from hikari.menus import actions


def test_age():
    assert age(1000, now=1030) == "just now" and age(0, now=7200) == "2h ago" and age(0, now=86400 * 3) == "3d ago"


def test_project_info_reports_changes_size_and_tag(repo):
    git(repo.root, "tag", "v1.2.0")
    (repo.root / "README.md").write_text("hello\nworld\n", encoding="utf-8")
    info = project_info(repo)
    assert info["status"] == "DIRTY (1)" and info["changed"].startswith("1 path(s)") and "insertion" in info["changed"]
    assert info["release"].startswith("v1.2.0 · local tag") and ".git" in info["size"]
    assert any("Latest release" in line for line in info_lines(info))


def test_project_info_local_folder(local_project):
    assert project_info(local_project)["status"] == "LOCAL"


def test_actions_rerun_needs_confirmation(repo, feed, monkeypatch):
    calls = []
    runs = [{"databaseId": 42, "workflowName": "CI", "conclusion": "failure", "headBranch": "main"}]

    def fake_gh(self, *args):
        calls.append(args)
        return json.dumps(runs) if args[:2] == ("run", "list") else ""

    monkeypatch.setattr(type(repo), "run_gh", fake_gh)
    feed(["1", "1", "4", "n"])
    actions.actions_hub(repo)
    assert len(calls) == 1
    feed(["1", "1", "5", "y"])
    actions.actions_hub(repo)
    assert calls[-1] == ("run", "rerun", "42", "--failed")


def test_actions_trigger_passes_ref_and_inputs(repo, feed, monkeypatch):
    calls = []

    def fake_gh(self, *args):
        calls.append(args)
        return json.dumps([{"id": 7, "name": "Build"}]) if args[:2] == ("workflow", "list") else ""

    monkeypatch.setattr(type(repo), "run_gh", fake_gh)
    feed(["2", "1", "dev", "channel=beta", "", "y"])
    actions.actions_hub(repo)
    assert calls[-1] == ("workflow", "run", "7", "--ref", "dev", "--raw-field", "channel=beta")
