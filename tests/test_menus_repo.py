"""Menus 6, 7, 8: RELEASE, REPOSITORY and .GITIGNORE."""
import subprocess

import pytest

from conftest import git
from hikari.menus import gitignore, release, repository
from hikari.menus.release import create, notes_preview, tags
from hikari.menus.repository import github


# ---------------------------------------------------------------- .gitignore
def test_gitignore_generate_for_python_project(tmp_path, feed):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='d'\n", encoding="utf-8")
    feed(["1"])
    gitignore.gitignore_menu(tmp_path, "demo")
    text = (tmp_path / ".gitignore").read_text()
    assert "__pycache__/" in text and ".env" in text


def test_gitignore_skip_creates_nothing(tmp_path, feed):
    feed(["0"])
    gitignore.gitignore_menu(tmp_path, "demo")
    assert not (tmp_path / ".gitignore").exists()


def test_gitignore_preview_then_decline(tmp_path, feed, monkeypatch):
    monkeypatch.setattr(gitignore, "confirm", lambda *a: False)
    feed(["2"])
    gitignore.gitignore_menu(tmp_path, "demo")
    assert not (tmp_path / ".gitignore").exists()


def test_gitignore_existing_view_scan_replace(tmp_path, feed, monkeypatch, capsys):
    path = tmp_path / ".gitignore"
    path.write_text("# c\nbuild/\n\ndist/\n", encoding="utf-8")
    feed(["1", "2", "3"])
    gitignore.gitignore_menu(tmp_path, "d")
    gitignore.gitignore_menu(tmp_path, "d")
    out = capsys.readouterr().out
    assert "build/" in out and "2 active rule(s)" in out
    monkeypatch.setattr(gitignore, "confirm", lambda *a: False)
    gitignore.gitignore_menu(tmp_path, "d")
    assert path.read_text() == "# c\nbuild/\n\ndist/\n"  # replacement declined → preserved


def test_gitignore_replace_confirmed_overwrites(tmp_path, feed, monkeypatch):
    path = tmp_path / ".gitignore"
    path.write_text("custom/\n", encoding="utf-8")
    monkeypatch.setattr(gitignore, "confirm", lambda *a: True)
    feed(["3"])
    gitignore.gitignore_menu(tmp_path, "d")
    assert "Environment / secrets" in path.read_text()


def test_offer_never_overwrites_existing(tmp_path, capsys):
    (tmp_path / ".gitignore").write_text("mine\n", encoding="utf-8")
    gitignore.offer_project_gitignore(tmp_path, "d")
    assert (tmp_path / ".gitignore").read_text() == "mine\n"
    assert "keeping the existing file" in capsys.readouterr().out


# ---------------------------------------------------------------- repository
def test_repository_back_is_cancelled(repo, feed):
    feed(["0"])
    assert repository.repository_hub(repo) is repo


def test_repository_init_on_local_project(local_project, feed, monkeypatch):
    monkeypatch.setattr(repository, "confirm", lambda *a: True)
    feed(["1", "1"])  # init, then generate .gitignore
    new = repository.repository_hub(local_project)
    assert (new.root / ".git").exists() and (new.root / ".gitignore").exists()
    assert type(new).__name__ == "GitRepo"


def test_repository_init_declined(local_project, feed, monkeypatch):
    monkeypatch.setattr(repository, "confirm", lambda *a: False)
    feed(["1"])
    assert repository.repository_hub(local_project) is local_project
    assert not (local_project.root / ".git").exists()


def test_repository_init_when_already_git(repo, feed, capsys):
    feed(["1"])
    repository.repository_hub(repo)
    assert "already initialized" in capsys.readouterr().out


def test_github_menu_requires_git(local_project, feed, capsys):
    feed(["2"])
    github.github_repo_menu(local_project)
    assert "Initialize Git locally first" in capsys.readouterr().out


def test_github_connect_existing_url(repo, feed, monkeypatch):
    monkeypatch.setattr(github, "confirm", lambda *a: True)
    feed(["2", "https://github.com/me/proj.git"])
    github.github_repo_menu(repo)
    assert repo.remote() == "https://github.com/me/proj"


@pytest.mark.parametrize("url", ["https://evil.example/x", "ftp://github.com/x", "--upload-pack=x"])
def test_github_connect_rejects_non_github_urls(repo, feed, url, capsys):
    feed(["2", url])
    github.github_repo_menu(repo)
    assert repo.remote() == "" and "Only a GitHub HTTPS or SSH URL" in capsys.readouterr().out


def test_github_change_origin_requires_explicit_choice(repo, feed, capsys):
    git(repo.root, "remote", "add", "origin", "https://github.com/me/a")
    feed(["2"])
    github.github_repo_menu(repo)
    assert "Choose [3] to change it" in capsys.readouterr().out and repo.remote().endswith("/a")


def test_github_change_origin_confirmed_and_declined(repo, feed):
    git(repo.root, "remote", "add", "origin", "https://github.com/me/a")
    feed(["3", "https://github.com/me/b", "n", "3", "https://github.com/me/b", "y"])
    github.github_repo_menu(repo)
    assert repo.remote().endswith("/a")
    github.github_repo_menu(repo)
    assert repo.remote().endswith("/b")


def test_github_change_origin_rejects_option_like_url(repo, feed, capsys):
    git(repo.root, "remote", "add", "origin", "https://github.com/me/a")
    feed(["3", "--evil"])
    github.github_repo_menu(repo)
    assert "Invalid remote URL" in capsys.readouterr().out


def test_github_create_validates_name_and_visibility(repo, feed, capsys):
    feed(["1", "bad name!"])
    github.github_repo_menu(repo)
    assert "Invalid repository name" in capsys.readouterr().out
    feed(["1", "good-name", "9"])
    github.github_repo_menu(repo)
    assert "Choose visibility explicitly" in capsys.readouterr().out


def test_github_create_calls_gh_without_pushing(repo, feed, monkeypatch):
    calls = []
    monkeypatch.setattr(repo, "run_gh", lambda *a: calls.append(a) or "created")
    monkeypatch.setattr(github, "confirm", lambda p: "Continue?" in p)  # no profile, but confirm creation
    feed(["1", "", "1"])
    github.github_repo_menu(repo)
    assert calls[0][:3] == ("repo", "create", repo.name) and "--private" in calls[0]
    assert not any("push" in c for c in calls)


# ---------------------------------------------------------------- release
@pytest.fixture
def releasable(make_repo):
    return make_repo({"VERSION": "1.0.0\n", "CHANGELOG.md": "# Changelog\n\n## 1.0.1\n- Fix things.\n\n## 1.0.0\n- First.\n"})


def test_release_creates_local_tag_with_changelog_notes(releasable, monkeypatch):
    monkeypatch.setattr(create, "confirm", lambda *a: True)
    create.release_interactive(releasable, version="v1.0.1", yes=True)
    assert releasable.tag_exists("v1.0.1")
    assert git(releasable.root, "log", "-1", "--format=%s") == "initial"  # release never makes commits


def test_release_refuses_dirty_tree(releasable, capsys):
    (releasable.root / "VERSION").write_text("1.0.2\n", encoding="utf-8")
    create.release_interactive(releasable, version="v1.0.1", yes=True)
    assert "uncommitted changes" in capsys.readouterr().out and not releasable.tag_exists("v1.0.1")


def test_release_refuses_duplicate_tag(releasable, capsys):
    git(releasable.root, "tag", "v1.0.1")
    create.release_interactive(releasable, version="v1.0.1", yes=True)
    assert "already exists locally" in capsys.readouterr().out


def test_release_rejects_invalid_version(releasable):
    with pytest.raises(ValueError):
        create.release_interactive(releasable, version="one.two", yes=True)


def test_parse_version_normalizes_prefix():
    assert create.parse_version("1.2.3") == "v1.2.3" and create.parse_version("v1.2.3") == "v1.2.3"
    with pytest.raises(ValueError):
        create.parse_version("1.2")


def test_release_current_requires_detected_version(make_repo, capsys):
    repo = make_repo({"README.md": "x\n"})
    create.release_interactive(repo, current=True)
    assert "no detected version" in capsys.readouterr().out


def test_release_menu_offers_current_version_not_a_future_one(releasable, feed, monkeypatch, capsys):
    monkeypatch.setattr(create, "confirm", lambda *a: True)
    feed(["1", "1"])  # release current version, then "use these notes"
    create.release_interactive(releasable)
    out = capsys.readouterr().out
    assert releasable.tag_exists("v1.0.0") and not releasable.tag_exists("v1.0.1")
    assert "Release current version (v1.0.0)" in out and "Quick" not in out and "Force" not in out


def test_release_menu_custom_version(releasable, feed, monkeypatch):
    monkeypatch.setattr(create, "confirm", lambda *a: True)
    feed(["2", "2.5.0", "1"])
    create.release_interactive(releasable)
    assert releasable.tag_exists("v2.5.0")


def test_release_menu_first_release_when_no_version_detected(make_repo, feed, monkeypatch, capsys):
    repo = make_repo({"README.md": "x\n"})
    monkeypatch.setattr(create, "confirm", lambda *a: True)
    feed(["1", "1"])
    create.release_interactive(repo)
    assert repo.tag_exists("v0.1.0") and "First release" in capsys.readouterr().out


def test_release_menu_unknown_choice(releasable, feed, capsys):
    feed(["3"])
    create.release_interactive(releasable)
    assert "Unknown choice" in capsys.readouterr().out and releasable.local_tags() == []


def test_release_cancel_menu(releasable, feed, capsys):
    feed(["0"])
    create.release_interactive(releasable)
    assert "Release cancelled" in capsys.readouterr().out and releasable.local_tags() == []


def test_release_falls_back_to_commit_notes(make_repo, monkeypatch, capsys):
    repo = make_repo({"VERSION": "0.1.0\n"})
    monkeypatch.setattr(create, "confirm", lambda *a: True)
    create.release_interactive(repo, version="v0.1.1", yes=True)
    assert "commit-derived draft" in capsys.readouterr().out and repo.tag_exists("v0.1.1")


def test_release_hub_flows(releasable, local_project, feed, capsys):
    feed(["0", "2", "x"])
    release.release_hub(releasable)           # back
    release.release_hub(local_project)        # manage on local project
    release.release_hub(releasable)           # unknown
    out = capsys.readouterr().out
    assert "requires a Git repository" in out and "Unknown choice" in out


def test_notes_preview_use_edit_and_cancel(releasable, feed):
    feed(["1"])
    assert notes_preview.release_notes_preview(releasable, "v1.0.1", "notes") == "notes"
    feed(["2", "line one", "line two", ".", "1"])
    assert notes_preview.release_notes_preview(releasable, "v1.0.1", "notes") == "line one\nline two"
    feed(["0"])
    assert notes_preview.release_notes_preview(releasable, "v1.0.1", "notes") is None


def test_edit_release_notes_empty_keeps_previous(feed):
    feed([".", ])
    assert notes_preview.edit_release_notes("old") == "old"


def test_tag_inventory_merges_sources_and_reports_missing_remote(releasable):
    git(releasable.root, "tag", "v1.0.0")
    items, issues = tags.release_tag_inventory(releasable)
    assert [i["tag"] for i in items] == ["v1.0.0"] and items[0]["local"] and not items[0]["remote"]
    assert any("No origin remote" in i for i in issues)


def test_tag_manager_delete_local_tag(releasable, feed, monkeypatch):
    git(releasable.root, "tag", "v1.0.0")
    monkeypatch.setattr(tags, "confirm", lambda *a: True)
    feed(["1", "4"])
    tags.release_manager(releasable)
    assert releasable.local_tags() == []


def test_tag_manager_invalid_selection_changes_nothing(releasable, feed, capsys):
    git(releasable.root, "tag", "v1.0.0")
    feed(["7"])
    tags.release_manager(releasable)
    assert "Invalid selection" in capsys.readouterr().out and releasable.local_tags() == ["v1.0.0"]


def test_tag_manager_with_no_tags(releasable, feed, capsys):
    feed(["0"])
    tags.release_manager(releasable)
    assert "No tags found" in capsys.readouterr().out


@pytest.mark.parametrize("heading", ["## [2.0.0] - 2026-11-29", "## v2.0.0", "## 2.0.0 (2026-11-29)",
                                     "## [2.0.0] (2026-11-29)", "## [v2.0.0] — 2026-11-29", "##  2.0.0"])
def test_changelog_heading_formats_are_recognised(tmp_path, heading):
    from hikari.core.release import build_changelog_notes
    (tmp_path / "CHANGELOG.md").write_text(f"# Changelog\n\n{heading}\n\n### Added\n- one\n- two\n\n## [1.0.0]\n- old\n", encoding="utf-8")
    notes = build_changelog_notes(tmp_path, "v2.0.0")
    assert "- one" in notes and "- two" in notes and "- old" not in notes and "### Added" in notes


@pytest.mark.parametrize("heading", ["## [2.0.0-dev]", "## 2.0.01", "## [2.0.0.1]"])
def test_changelog_heading_does_not_match_other_versions(tmp_path, heading):
    from hikari.core.release import build_changelog_notes
    (tmp_path / "CHANGELOG.md").write_text(f"# C\n\n{heading}\n- x\n", encoding="utf-8")
    assert build_changelog_notes(tmp_path, "v2.0.0") == ""


def test_changelog_diagnosis_lists_headings(tmp_path):
    from hikari.core.release import changelog_diagnosis
    assert "No changelog file" in changelog_diagnosis(tmp_path, "v2.0.0")[0]
    (tmp_path / "CHANGELOG.md").write_text("# C\n\n## [2.0.0-dev]\n- x\n\n## [1.0.0]\n", encoding="utf-8")
    text = "\n".join(changelog_diagnosis(tmp_path, "v2.0.0"))
    assert "CHANGELOG.md" in text and "## [2.0.0-dev]" in text and "## [2.0.0] - date" in text
