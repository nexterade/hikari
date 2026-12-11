"""RELEASE → attachments (extra GitHub Release assets)."""
from unittest.mock import patch

import pytest

from hikari.cli import parser
from hikari.menus.release import attachments as att
from hikari.menus.release.create import release_interactive


@pytest.fixture
def files(tmp_path):
    (tmp_path / "hasil").mkdir()
    for n in ("a.ipk", "b.ipk"):
        (tmp_path / "hasil" / n).write_bytes(b"data")
    (tmp_path / "empty.bin").write_bytes(b"")
    (tmp_path / "bad#name.zip").write_bytes(b"x")
    (tmp_path / ".env").write_text("SECRET=1")
    return tmp_path


def test_glob_relative_to_root(files):
    got = att.resolve_attachments("hasil/*.ipk", files)
    assert [p.name for p in got] == ["a.ipk", "b.ipk"] and all(p.is_absolute() for p in got)


@pytest.mark.parametrize("raw", ["", "missing.zip", "hasil", "empty.bin", "bad#name.zip", "nomatch/*.x"])
def test_invalid_inputs_rejected(files, raw):
    with pytest.raises(ValueError):
        att.resolve_attachments(raw, files)


def test_duplicate_asset_names_rejected(files, tmp_path):
    other = tmp_path / "x"; other.mkdir(); (other / "a.ipk").write_bytes(b"1")
    first = att.resolve_attachments("hasil/a.ipk", files)
    with pytest.raises(ValueError, match="unik"):
        att.merge_attachments(first, att.resolve_attachments(str(other / "a.ipk"), files))
    assert att.merge_attachments(first, first) == first


def test_sensitive_detection(files):
    assert att.is_sensitive(files / ".env") and att.is_sensitive(files / "k.pem")
    assert not att.is_sensitive(files / "hasil" / "a.ipk")


def test_collect_add_remove_clear(files, feed):
    feed(["y", "1", "hasil/*.ipk", "2", "1", "0"])
    got = att.collect_attachments(files)
    assert [p.name for p in got] == ["b.ipk"]
    feed(["1", "hasil/a.ipk", "3", "0"])
    assert att.collect_attachments(files, att.resolve_attachments("hasil/b.ipk", files)) == []


def test_collect_declined_returns_empty(files, feed):
    feed(["n"])
    assert att.collect_attachments(files) == []


def test_sensitive_file_needs_confirmation(files, feed):
    feed(["y", "1", ".env", "n", "0"])
    assert att.collect_attachments(files) == []


def test_github_release_passes_assets_to_gh(repo, files):
    with patch.object(repo, "run_gh") as gh:
        repo.github_release("v1.0.0", "notes", att.resolve_attachments("hasil/*.ipk", files))
    args = gh.call_args.args
    assert args[:3] == ("release", "create", "v1.0.0") and args[-2].endswith("a.ipk") and args[-1].endswith("b.ipk")
    with patch.object(repo, "run_gh") as gh:
        repo.github_release("v1.0.0", "notes")
    assert gh.call_args.args[-1] == "notes"


def test_cli_attach_flag_repeatable():
    args = parser().parse_args(["release", "--attach", "a", "--attach", "b"])
    assert args.attach == ["a", "b"]


def _publish(repo, **kw):
    with patch.object(repo, "has_remote", return_value=True), patch.object(repo, "remote_tag_exists", return_value=False), \
         patch.object(repo, "github_release_exists", return_value=False), patch.object(repo, "push_tag"), \
         patch.object(repo, "github_release") as gh:
        release_interactive(repo, version="v1.0.0", yes=True, **kw)
    return gh


def test_release_yes_uploads_attach_files(make_repo, files):
    repo = make_repo()
    gh = _publish(repo, attach=[str(files / "hasil" / "a.ipk")])
    assert repo.tag_exists("v1.0.0")
    assert [p.name for p in gh.call_args.args[2]] == ["a.ipk"]


def test_release_with_bad_attachment_changes_nothing(make_repo, files, capsys):
    repo = make_repo()
    gh = _publish(repo, attach=[str(files / "nope.zip")])
    assert not repo.tag_exists("v1.0.0") and not gh.called
    assert "Invalid attachment" in capsys.readouterr().out


def test_release_failure_prints_recovery_not_crash(make_repo, files, capsys):
    from hikari.core.errors import GitError
    repo = make_repo()
    with patch.object(repo, "has_remote", return_value=True), patch.object(repo, "remote_tag_exists", return_value=False), \
         patch.object(repo, "github_release_exists", return_value=False), patch.object(repo, "push_tag"), \
         patch.object(repo, "github_release", side_effect=GitError("upload failed")):
        release_interactive(repo, version="v1.0.0", yes=True, attach=[str(files / "hasil" / "a.ipk")])
    out = capsys.readouterr().out
    assert "upload failed" in out and "gh release upload" in out and "verified" not in out


# ---- v2.2.1: retry + recovery -------------------------------------------------
from hikari.core.errors import GitError
from hikari.menus.release import publish as pub


def test_transient_detection():
    assert pub.is_transient('Post "https://api.github.com/graphql": net/http: TLS handshake timeout')
    assert pub.is_transient("HTTP 502 Bad Gateway")
    assert not pub.is_transient("HTTP 401: Bad credentials") and not pub.is_transient("tag already exists")


def test_retries_transient_then_succeeds(repo, files, monkeypatch):
    monkeypatch.setattr(pub.time, "sleep", lambda s: None)
    calls = []
    def flaky(*a):
        calls.append(1)
        if len(calls) < 3:
            raise GitError("TLS handshake timeout")
    with patch.object(repo, "github_release_exists", return_value=False), patch.object(repo, "github_release", side_effect=flaky):
        assert pub.publish_release(repo, "v1.0.0", "n", [], interactive=False) is True
    assert len(calls) == 3


def test_non_transient_error_is_not_retried(repo, monkeypatch, capsys):
    monkeypatch.setattr(pub.time, "sleep", lambda s: None)
    with patch.object(repo, "github_release_exists", return_value=False), \
         patch.object(repo, "github_release", side_effect=GitError("HTTP 401 bad credentials")) as gh:
        assert pub.publish_release(repo, "v1.0.0", "n", [], interactive=False) is False
    assert gh.call_count == 1


def test_exhausted_retries_print_filled_recovery_command(repo, files, monkeypatch, capsys):
    monkeypatch.setattr(pub.time, "sleep", lambda s: None)
    asset = att.resolve_attachments("hasil/a.ipk", files)
    with patch.object(repo, "github_release_exists", return_value=False), \
         patch.object(repo, "github_release", side_effect=GitError("TLS handshake timeout")) as gh:
        assert pub.publish_release(repo, "v1.0.0", "my notes", asset, interactive=False) is False
    out = capsys.readouterr().out
    assert gh.call_count == pub.AUTO_ATTEMPTS
    assert "<" not in out.split("Recover manually")[1]  # no placeholders left
    assert str(asset[0]) in out and "--notes-file" in out and "gh release upload" in out
    saved = next((__import__("os").environ and __import__("pathlib").Path(__import__("os").environ["HIKARI_HOME"])).rglob("v1.0.0.md"))
    assert saved.read_text().strip() == "my notes"


def test_manual_retry_uploads_only_files_when_release_exists(repo, files, feed, monkeypatch):
    monkeypatch.setattr(pub.time, "sleep", lambda s: None)
    asset = att.resolve_attachments("hasil/a.ipk", files)
    state = {"exists": False}
    def create(*a):
        state["exists"] = True            # created, but the upload part then failed
        raise GitError("connection reset by peer")
    with patch.object(repo, "github_release_exists", side_effect=lambda v: state["exists"]), \
         patch.object(repo, "github_release", side_effect=create), \
         patch.object(repo, "github_release_upload") as up:
        feed(["1"])
        assert pub.publish_release(repo, "v1.0.0", "n", asset, interactive=True) is True
    up.assert_called_once()


# ---- v2.2.2: resume a release whose tag exists but GitHub Release is missing ---
from tests.conftest import git as _git  # noqa: E402


def _resume_repo(make_repo):
    repo = make_repo({"VERSION": "1.0.0\n", "CHANGELOG.md": "# Changelog\n\n## [1.0.0] - x\n\n- first\n"})
    _git(repo.root, "tag", "-a", "v1.0.0", "-m", "Release v1.0.0")
    return repo


def _run_resume(repo, feed, answers, remote_tag, release_exists=False, **kw):
    feed(answers)
    with patch.object(repo, "has_remote", return_value=True), patch.object(repo, "remote_tag_exists", return_value=remote_tag), \
         patch.object(repo, "github_release_exists", return_value=release_exists), patch.object(repo, "push_tag") as push, \
         patch.object(repo, "github_release") as gh:
        release_interactive(repo, version="v1.0.0", **kw)
    return push, gh


def test_resume_pushes_missing_tag_and_creates_release(make_repo, feed, capsys):
    repo = _resume_repo(make_repo)
    # confirm resume, notes menu "1", decline attachments, confirm publish
    push, gh = _run_resume(repo, feed, ["y", "1", "n", "y"], remote_tag=False)
    assert push.called and gh.called
    assert "RESUME" in capsys.readouterr().out


def test_resume_skips_push_when_remote_tag_exists(make_repo, feed):
    repo = _resume_repo(make_repo)
    push, gh = _run_resume(repo, feed, ["y", "1", "n", "y"], remote_tag=True)
    assert not push.called and gh.called


def test_resume_declined_changes_nothing(make_repo, feed):
    repo = _resume_repo(make_repo)
    push, gh = _run_resume(repo, feed, ["n"], remote_tag=True)
    assert not push.called and not gh.called


def test_resume_never_automatic_with_yes(make_repo, feed, capsys):
    repo = _resume_repo(make_repo)
    push, gh = _run_resume(repo, feed, [], remote_tag=True, yes=True)
    assert not push.called and not gh.called and "interactively" in capsys.readouterr().out


def test_existing_release_still_refused_with_upload_hint(make_repo, feed, capsys):
    repo = _resume_repo(make_repo)
    push, gh = _run_resume(repo, feed, [], remote_tag=True, release_exists=True)
    out = capsys.readouterr().out
    assert not gh.called and "already exists" in out and "gh release upload" in out


def test_resume_keeps_tag_when_push_fails(make_repo, feed, capsys):
    repo = _resume_repo(make_repo)
    feed(["y", "1", "n", "y"])
    with patch.object(repo, "has_remote", return_value=True), patch.object(repo, "remote_tag_exists", return_value=False), \
         patch.object(repo, "github_release_exists", return_value=False), \
         patch.object(repo, "push_tag", side_effect=GitError("TLS handshake timeout")), patch.object(repo, "github_release") as gh:
        release_interactive(repo, version="v1.0.0")
    assert repo.tag_exists("v1.0.0") and not gh.called and "Could not push tag" in capsys.readouterr().out
