"""GUI server, api and files: auth, safety rules and the buttons."""
import json
import os
import threading
import urllib.error
import urllib.request

import pytest

from conftest import git
from hikari.gui import api, files
from hikari.gui.server import create_server


@pytest.fixture
def server():
    srv = create_server(0, "secret-token")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, path, body=None, token="secret-token", headers=None):
    port = srv.server_address[1]
    hdrs = {"Cookie": f"hk{port}={token}", **({"X-Hikari": "1"} if body else {}), **(headers or {})}
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers=hdrs,
                                 data=json.dumps(body).encode() if body else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def test_token_and_host_are_required(server):
    assert call(server, "/", token="wrong")[0] == 403
    assert call(server, "/api/buttons", headers={"Host": "evil.example"})[0] == 403
    assert call(server, "/")[0] == 200 and call(server, "/app.js")[0] == 200


def test_post_needs_the_custom_header(server, tmp_path):
    body = {"op": "mkdir", "path": str(tmp_path), "name": "x"}
    assert call(server, "/api/fs", body, headers={"X-Hikari": ""})[0] == 403
    assert not (tmp_path / "x").exists()


def test_state_and_status_button(server, repo):
    status, raw = call(server, f"/api/state?path={repo.root}")
    assert status == 200 and json.loads(raw)["info"]["status"] == "CLEAN"
    status, raw = call(server, "/api/command", {"path": str(repo.root), "name": "status"})
    assert status == 200 and "PROJECT STATUS" in json.loads(raw)["output"]


def test_commit_button_refuses_secrets(repo):
    (repo.root / ".env").write_text("T=1", encoding="utf-8")
    with pytest.raises(ValueError, match="Secret-like"):
        api.command(str(repo.root), "commit", "x")
    assert git(repo.root, "log", "-1", "--format=%s") == "initial"


def test_values_cannot_become_options(repo):
    for name, value in (("switch", "--orphan"), ("release", "1;rm"), ("run-cancel", "-1")):
        with pytest.raises(ValueError):
            api.command(str(repo.root), name, value)


def test_custom_buttons_run_only_saved_commands(repo):
    api.save_button("hello", "echo hi")
    assert api.run_button(str(repo.root), "hello")["output"] == "hi"
    with pytest.raises(ValueError):
        api.run_button(str(repo.root), "nope")
    assert api.save_button("hello", "") == []


def test_edit_detects_outside_changes(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("one", encoding="utf-8")
    opened = files.read_text(str(path))
    os.utime(path, ns=(1, 1))
    with pytest.raises(ValueError, match="changed on disk"):
        files.save_text(str(path), "two", opened["mtime"])


def test_file_operations_never_overwrite(tmp_path):
    files.operate("newfile", str(tmp_path), "a")
    with pytest.raises(FileExistsError):
        files.operate("newfile", str(tmp_path), "a")
    moved = files.operate("trash", str(tmp_path / "a"))
    assert os.path.exists(moved) and not (tmp_path / "a").exists()


def test_root_save_keeps_a_backup(tmp_path, monkeypatch):
    fake = tmp_path / "su"
    fake.write_text('#!/bin/sh\nexec sh -c "$2"\n', encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("HIKARI_SU", str(fake))
    target = tmp_path / "it's a config.yaml"
    target.write_text("old", encoding="utf-8")
    files.save_text(str(target), "new", root=True)
    assert target.read_text() == "new" and (tmp_path / "it's a config.yaml.hv.bak").read_text() == "old"
    assert "su" in [e["name"] for e in files.list_dir(str(tmp_path), root=True)["entries"]]
    assert files.read_text(str(target), root=True)["content"] == "new"
