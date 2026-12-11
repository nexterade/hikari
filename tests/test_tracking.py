import json

import pytest

from hikari import tracking
from hikari.core import history
from hikari.tracking import ACTIVE_ACTION_RESULT, PENDING_DETAIL


@pytest.fixture
def active():
    result = {"status": "SUCCESS", "detail": PENDING_DETAIL}
    token = ACTIVE_ACTION_RESULT.set(result)
    yield result
    ACTIVE_ACTION_RESULT.reset(token)


@pytest.mark.parametrize("text,status", [
    ("Push cancelled. No changes were made.", "CANCELLED"),
    ("GitHub Release deletion failed: unavailable", "FAILED"),
    ("Unknown choice. No changes were made.", "FAILED"),
    ("This operation requires a Git repository.", "BLOCKED"),
    ("Tag v1 already exists locally. Refusing duplicate", "BLOCKED"),
])
def test_warning_outcome_classifies_final_outcomes(text, status):
    assert tracking.warning_outcome(text)[0] == status


@pytest.mark.parametrize("text", ["Uncommitted changes detected.", "No origin remote configured; showing local tags only."])
def test_warning_outcome_ignores_informational_warnings(text):
    assert tracking.warning_outcome(text) is None


def test_messages_outside_an_action_only_print(capsys):
    tracking.success("fine"); tracking.warning("hmm"); tracking.error("bad")
    assert capsys.readouterr().out.count("\n") == 3


def test_success_sets_outcome(active, capsys):
    tracking.success("Release published")
    assert active == {"status": "SUCCESS", "detail": "Release published"}


def test_error_marks_failed(active, capsys):
    tracking.error("boom")
    assert active["status"] == "FAILED" and active["detail"] == "boom"


def test_cancel_warning_marks_cancelled(active, capsys):
    tracking.warning("Release cancelled. No changes were made.")
    assert active["status"] == "CANCELLED"


def test_blocked_followup_keeps_prior_success(active, capsys):
    tracking.success("Local release tag created: v1")
    tracking.warning("No remote configured; GitHub publication skipped.")
    assert active["status"] == "SUCCESS" and "skipped" in active["detail"]


def test_failed_followup_after_success_is_reported_as_partial(active, capsys):
    tracking.success("Repository created")
    tracking.warning("Some topics failed: unable to apply")
    assert active["status"] == "FAILED" and active["detail"].startswith("Partial:")


def test_detail_is_single_line_and_truncated(active):
    tracking.set_action_outcome("FAILED", "a\n b   " + "x" * 400)
    assert "\n" not in active["detail"] and len(active["detail"]) <= 180


def test_set_outcome_without_active_action_is_noop():
    tracking.set_action_outcome("FAILED", "ignored")  # must not raise


def test_history_is_stored_outside_the_repo(repo, isolated_home):
    history.record_action(repo.root, "STATUS", "SUCCESS", "ok")
    path = history.action_log_path(repo.root)
    assert isolated_home in path.parents and repo.root not in path.parents
    assert history.read_actions(repo.root)[0]["action"] == "STATUS"


def test_history_keeps_only_the_latest_records(repo):
    for i in range(40):
        history.record_action(repo.root, f"A{i}", "SUCCESS")
    records = history.read_actions(repo.root)
    assert len(records) == history.MAX_RECORDS and records[-1]["action"] == "A39"


def test_history_truncates_fields_and_survives_corrupt_file(repo):
    history.record_action(repo.root, "x" * 100, "y" * 100, "z" * 500)
    rec = history.read_actions(repo.root)[0]
    assert (len(rec["action"]), len(rec["status"]), len(rec["detail"])) == (48, 24, 180)
    history.action_log_path(repo.root).write_text("{not json", encoding="utf-8")
    assert history.read_actions(repo.root) == []
    history.record_action(repo.root, "A", "SUCCESS")
    assert len(history.read_actions(repo.root)) == 1


def test_history_never_stores_extra_fields(repo):
    history.record_action(repo.root, "PUSH", "SUCCESS", "done")
    rec = json.loads(history.action_log_path(repo.root).read_text())[0]
    assert set(rec) == {"time", "action", "status", "detail"}
