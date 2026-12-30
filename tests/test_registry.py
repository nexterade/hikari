from hikari.menus import BY_KEY, OPERATIONS, Operation
from hikari.snapshot import dashboard_snapshot


def test_twelve_operations_in_order():
    assert [op.key for op in OPERATIONS] == [str(i) for i in range(1, 14)]
    assert [op.label for op in OPERATIONS] == [
        "STATUS", "SCAN", "PULL", "PUSH", "SYNC", "RELEASE", "REPOSITORY", ".GITIGNORE", "MANAGE",
        "GIT GUIDE", "TROUBLESHOOT", "ACTIONS", "MISC"]


def test_gating_flags_match_the_documented_behavior():
    needs_git = {op.key for op in OPERATIONS if op.needs_git}
    needs_remote = {op.key for op in OPERATIONS if op.needs_remote}
    assert needs_git == {"3", "4", "5", "6", "9", "12"}
    assert needs_remote == {"3", "4", "12"}
    assert "11" not in needs_git  # local TROUBLESHOOT is a documented feature


def test_every_operation_is_complete():
    for op in OPERATIONS:
        assert isinstance(op, Operation) and callable(op.run)
        assert op.description and op.tracked
    assert BY_KEY["13"].tracked == "MISCELLANEOUS"


def test_snapshot_for_local_project(local_project):
    snap = dashboard_snapshot(local_project)
    assert set(snap) == {"version", "files", "next_step", "last_update", "size"}


def test_snapshot_for_clean_repo(repo):
    snap = dashboard_snapshot(repo)
    assert snap["working_tree"] == "CLEAN" and snap["sync"] == "no upstream configured"
    assert snap["next_step"] == "Inspect status or scan files"
    assert snap["last_commit"].endswith("initial")


def test_snapshot_counts_changes_and_suggests_review(repo):
    (repo.root / "README.md").write_text("changed\n", encoding="utf-8")
    (repo.root / "new.txt").write_text("n\n", encoding="utf-8")
    snap = dashboard_snapshot(repo)
    assert snap["working_tree"] == "DIRTY"
    assert "2 path(s)" in snap["changes"] and "1 modified" in snap["changes"] and "1 untracked" in snap["changes"]
    assert snap["next_step"] == "Review local changes before committing"
