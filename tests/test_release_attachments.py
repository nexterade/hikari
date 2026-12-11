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
