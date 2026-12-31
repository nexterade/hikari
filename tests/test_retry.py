"""3.7.0: automatic retry."""
import subprocess

import pytest

from hikari.core import retry
from hikari.core.errors import GitError
from hikari.core.repo import GitRepo

EOF_ERROR = 'Post "https://api.github.com/user/repos": EOF'


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(retry.time, "sleep", lambda s: None)
    monkeypatch.delenv("HIKARI_RETRY", raising=False)


def scripted(*errors):
    """A call that fails with each error in turn, then succeeds."""
    calls = []

    def call():
        calls.append(1)
        if len(calls) <= len(errors):
            return subprocess.CompletedProcess([], 1, "", errors[len(calls) - 1])
        return subprocess.CompletedProcess([], 0, "ok", "")

    return call, calls


def test_recovers_after_network_errors():
    call, calls = scripted(EOF_ERROR, "Could not resolve host: github.com")
    assert retry.run(call).returncode == 0 and len(calls) == 3


def test_gives_up_after_the_limit(monkeypatch):
    monkeypatch.setenv("HIKARI_RETRY", "3")
    call, calls = scripted(*[EOF_ERROR] * 9)
    assert retry.run(call).returncode == 1 and len(calls) == 3


@pytest.mark.parametrize("message", ["HTTP 401: Bad credentials", " ! [rejected] main (non-fast-forward)",
                                     "Name already exists on this account"])
def test_permanent_errors_are_not_repeated(message):
    call, calls = scripted(message)
    retry.run(call)
    assert len(calls) == 1


def test_unsafe_action_repeats_only_when_nothing_was_sent():
    call, calls = scripted(EOF_ERROR)
    assert retry.run(call, safe=False).returncode == 1 and len(calls) == 1
    call, calls = scripted("dial tcp: lookup api.github.com: no such host")
    assert retry.run(call, safe=False).returncode == 0 and len(calls) == 2


def test_verified_action_is_not_repeated_when_already_done():
    call, calls = scripted(EOF_ERROR)
    assert retry.run(call, safe=False, done=lambda: True).returncode == 0 and len(calls) == 1
    call, calls = scripted(EOF_ERROR)
    assert retry.run(call, safe=False, done=lambda: False).returncode == 0 and len(calls) == 2


def test_unknown_state_stops_the_retry():
    def unknown():
        raise GitError("offline")

    call, calls = scripted(EOF_ERROR)
    assert retry.run(call, done=unknown).returncode == 1 and len(calls) == 1


def test_git_lock_is_retried_for_local_commands():
    call, calls = scripted("fatal: Unable to create '/p/.git/index.lock': File exists.")
    assert retry.run(call, network=False).returncode == 0 and len(calls) == 2
    call, calls = scripted(EOF_ERROR)
    assert retry.run(call, network=False).returncode == 1 and len(calls) == 1


def test_run_gh_warns_when_an_unsafe_request_may_have_arrived(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    failed = subprocess.CompletedProcess([], 1, "", EOF_ERROR)
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a) or failed)
    with pytest.raises(GitError, match="may have reached GitHub"):
        GitRepo(tmp_path).run_gh("workflow", "run", "1")
    assert len(calls) == 1
