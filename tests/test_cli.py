"""Command-line grammar, dispatch and non-interactive commands."""
import json

import pytest

from conftest import git
from hikari import cli
from hikari.cli import grammar as parser_mod, handlers


def run(*argv):
    cli.main(list(argv))


def test_every_documented_command_parses():
    p = cli.build_parser()
    for argv in (["status", "--json"], ["scan"], ["pull"], ["push"], ["sync", "--yes"], ["force-sync"],
                 ["release", "minor", "--yes"], ["release", "notes", "--from", "v1", "--template", "github"],
                 ["release-manager"], ["undo-redo"], ["action-status"], ["doctor"], ["completion", "bash"],
                 ["init", "x", "--template", "empty"], ["watch", "--interval", "5"], ["notes", "add", "hi"],
                 ["time", "report", "--week"], ["diff", "--staged"], ["conflict"], ["repos", "list"],
                 ["pr", "list"], ["issue", "create", "--fill"], ["actions", "logs", "1"], ["plugins", "info", "x"]):
        assert p.parse_args(argv).command == argv[0]


def test_commands_set_matches_parser():
    p = cli.build_parser()
    sub = next(a for a in p._actions if a.dest == "command")
    assert set(sub.choices) == set(parser_mod.COMMANDS)


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        run("--version")
    assert exc.value.code == 0 and capsys.readouterr().out.startswith("hikari ")


def test_status_json_for_git_repo(repo, capsys):
    run("--path", str(repo.root), "status", "--json")
    data = json.loads(capsys.readouterr().out)
    assert data["working_tree"] == "CLEAN" and data["last_commit"]["subject"] == "initial"
    assert data["sync"] == "no upstream" and set(data["changes"]) == {"modified", "added", "deleted", "untracked"}


def test_status_json_for_local_folder(local_project, capsys):
    run("--path", str(local_project.root), "status", "--json")
    assert json.loads(capsys.readouterr().out)["working_tree"] == "LOCAL"


def test_path_shorthand(repo, capsys):
    run(str(repo.root), "status")
    assert "PROJECT STATUS" in capsys.readouterr().out


def test_git_only_command_on_plain_folder_fails_cleanly(local_project, capsys):
    with pytest.raises(SystemExit) as exc:
        run("--path", str(local_project.root), "pull")
    assert exc.value.code == 1 and "not a Git repository" in capsys.readouterr().out


def test_scan_works_on_plain_folder(local_project, capsys):
    run("--path", str(local_project.root), "scan")
    assert "a.py" in capsys.readouterr().out


def test_action_status_command(repo, capsys):
    run("--path", str(repo.root), "action-status")
    assert "ACTION STATUS" in capsys.readouterr().out


def test_completion_scripts(capsys):
    for shell in ("bash", "zsh", "fish"):
        run("completion", shell)
    out = capsys.readouterr().out
    assert "hikari" in out and "release-manager" in out


def test_init_scaffolds_project(tmp_path, capsys):
    run("init", str(tmp_path / "newproj"), "--template", "python-lib")
    assert (tmp_path / "newproj" / "pyproject.toml").exists()


def test_doctor_runs(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        run("doctor", str(tmp_path))
    assert exc.value.code in (0, 1) and "python" in capsys.readouterr().out.lower()


def test_notes_roundtrip(repo, capsys, feed):
    run("--path", str(repo.root), "notes", "add", "remember", "this")
    run("--path", str(repo.root), "notes", "list")
    assert "remember this" in capsys.readouterr().out
    feed(["y"])
    run("--path", str(repo.root), "notes", "clear")
    assert "Notes cleared." in capsys.readouterr().out


def test_notes_add_requires_text(repo, capsys):
    with pytest.raises(SystemExit):
        run("--path", str(repo.root), "notes", "add")
    assert "Usage" in capsys.readouterr().out


def test_time_tracking_cycle(repo, capsys):
    run("--path", str(repo.root), "time", "start")
    run("--path", str(repo.root), "time", "stop")
    run("--path", str(repo.root), "time", "report")
    assert "Session recorded" in capsys.readouterr().out


def test_diff_shows_stat(repo, capsys):
    (repo.root / "README.md").write_text("changed\n", encoding="utf-8")
    run("--path", str(repo.root), "diff", "--stat")
    assert "README.md" in capsys.readouterr().out


def test_conflict_with_none(repo, capsys):
    run("--path", str(repo.root), "conflict")
    assert "Tidak ada konflik" in capsys.readouterr().out


def test_repos_registry(repo, tmp_path, capsys):
    run("--path", str(repo.root), "repos", "add", str(repo.root))
    run("--path", str(repo.root), "repos", "list")
    assert str(repo.root) in capsys.readouterr().out


def test_repos_requires_target(repo, capsys):
    with pytest.raises(SystemExit):
        run("--path", str(repo.root), "repos", "add")


def test_github_commands_validate_before_calling_gh(repo, capsys):
    with pytest.raises(SystemExit):
        run("--path", str(repo.root), "pr", "view", "abc")
    with pytest.raises(SystemExit):
        run("--path", str(repo.root), "issue", "create")
    with pytest.raises(SystemExit):
        run("--path", str(repo.root), "actions", "merge", "1")
    assert capsys.readouterr().out.count("✗") == 3


def test_plugins_listing_and_disable(repo, isolated_home, monkeypatch, capsys):
    run("--path", str(repo.root), "plugins")
    assert "No local plugins" in capsys.readouterr().out
    (isolated_home / "plugins").mkdir()
    (isolated_home / "plugins" / "demo.py").write_text("x=1\n", encoding="utf-8")
    monkeypatch.setenv("HIKARI_NO_PLUGINS", "1")
    run("--path", str(repo.root), "plugins")
    out = capsys.readouterr().out
    assert "demo" in out and "disabled by HIKARI_NO_PLUGINS=1" in out


def test_release_notes_write_refuses_duplicates(tmp_path):
    handlers.write_release_notes(tmp_path, "## v1.0.0\n\n- a\n", "v1.0.0")
    with pytest.raises(ValueError):
        handlers.write_release_notes(tmp_path, "## v1.0.0\n\n- b\n", "v1.0.0")
    handlers.write_release_notes(tmp_path, "## v1.1.0\n\n- c\n", "v1.1.0")
    text = (tmp_path / "docs" / "CHANGELOG.md").read_text()
    assert text.index("v1.1.0") < text.index("v1.0.0")


def test_release_notes_command_prints(repo, capsys):
    git(repo.root, "tag", "v0.0.1")
    (repo.root / "x.txt").write_text("x", encoding="utf-8"); git(repo.root, "add", "-A"); git(repo.root, "commit", "-qm", "feat: add x")
    run("--path", str(repo.root), "release", "notes", "--from-last-tag", "--version", "v0.0.2")
    assert "add x" in capsys.readouterr().out


def test_no_command_opens_dashboard(repo, feed, capsys):
    feed(["0"])
    run("--path", str(repo.root))
    out = capsys.readouterr().out
    assert "OPERATIONS" in out and "H I K A R I" in out


def test_statusjson_module_payload_shape(repo, tmp_path):
    from hikari.cli.statusjson import status_json
    data = status_json(repo, repo.root)
    assert data["project"] == repo.name and data["hikari_version"] and data["timestamp"].endswith("Z")
