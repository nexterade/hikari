"""3.6.0: history report (journal) and the changed-file browser (filebrowser, filedetail, report)."""
import json

from hikari import cli
from hikari.core import journal
from hikari.core.filedetail import changed_files, file_detail
from hikari.menus.filebrowser import browse_changes
from hikari.menus.manage.report import history_report
from hikari.wizard import run_operation


def test_history_merges_entries_with_before_and_after(repo):
    with journal.track(repo, "COMMIT"):
        (repo.root / "n.txt").write_text("x\n", encoding="utf-8")
        repo.add_all()
        repo.commit("feat: add | pipe")
    with journal.track(repo, "STATUS"):
        pass
    json_path, md_path = journal.report_paths(repo.root)
    entries = json.loads(json_path.read_text(encoding="utf-8"))["entries"]
    assert [e["action"] for e in entries] == ["COMMIT", "STATUS"]
    assert any(c["field"] == "commit" for c in entries[0]["changes"]) and entries[1]["changes"] == []
    text = md_path.read_text(encoding="utf-8")
    assert "| What | Before | After |" in text and "add \\| pipe" in text
    assert not str(json_path).startswith(str(repo.root))


def test_damaged_history_is_kept_aside(repo):
    json_path, _ = journal.report_paths(repo.root)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text("{broken", encoding="utf-8")
    with journal.track(repo, "STATUS"):
        pass
    assert list(json_path.parent.glob("*.damaged-*"))


def test_dashboard_and_cli_actions_are_recorded(repo, capsys, feed, tmp_path):
    run_operation(repo, "1")
    assert journal.read_entries(repo.root)[-1]["action"] == "STATUS"
    cli.main(["--path", str(repo.root), "history", "--dir", str(tmp_path / "rep")])
    assert str(tmp_path / "rep") in capsys.readouterr().out
    feed([""])
    history_report(repo)


def test_file_browser_shows_diff_and_hides_secrets(repo, feed, capsys):
    (repo.root / "README.md").write_text("hello\nworld\n", encoding="utf-8")
    (repo.root / ".env").write_text("TOKEN=topsecret\n", encoding="utf-8")
    items = changed_files(repo)
    assert [(i["kind"], i["path"]) for i in items] == [("modified", "README.md"), ("untracked", ".env")]
    facts, body, is_diff = file_detail(repo, items[0])
    assert is_diff and "+world" in body and ("Lines", "+1 -0") in facts
    feed(["1", "2", "9", ""])
    browse_changes(repo)
    out = capsys.readouterr().out
    assert "+world" in out and "topsecret" not in out and "content hidden" in out
