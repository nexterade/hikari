"""Automatic retry for network calls and short-lived Git locks.

Rules:
- Errors that prove nothing was sent (DNS, refused, TLS handshake) are always retried.
- Ambiguous errors (EOF, reset, 5xx) are retried only when repeating is harmless, or when
  ``done`` can verify that the first try did not take effect.
- Everything else (auth, rejected push, conflicts) is returned at once.

``HIKARI_RETRY`` sets the total number of attempts (default 5, ``1`` turns retrying off).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

DEFAULT_ATTEMPTS = 5
MAX_DELAY = 16

_PERMANENT = re.compile(
    r"authentication failed|permission denied|could not read username|bad credentials|rate limit"
    r"|\[rejected\]|\[remote rejected\]|non-fast-forward|already exists|http 40[134]|returned error: 40[134]", re.I)
_LOCK = re.compile(r"unable to create '[^']*\.lock': file exists|cannot lock ref [^\n]*\.lock': file exists", re.I)
_UNSENT = re.compile(
    r"could not resolve host|no such host|temporary failure in name resolution|temporary failure|connection refused"
    r"|network is unreachable|no route to host|tls handshake|failed to connect|couldn'?t connect|dial tcp"
    r"|error connecting to", re.I)
_AMBIGUOUS = re.compile(
    r"timed? ?out|\beof\b|connection reset|connection closed|broken pipe|remote end hung up|rpc failed"
    r"|unexpected disconnect|ssl_error|ssl_connect|gnutls|stream \d+ was not closed|stream error"
    r"|\b50[0234] |\b50[234]\b|returned error: 5\d\d|http 5\d\d|bad gateway|service unavailable|gateway time-out", re.I)

_GIT_NETWORK = {"push", "pull", "fetch", "ls-remote", "clone"}
_GH_REPEATABLE = {("repo", "view"), ("repo", "edit"), ("release", "view"), ("release", "list"),
                  ("release", "upload"), ("run", "view"), ("run", "list"), ("run", "download"),
                  ("workflow", "list"), ("auth", "status")}


def max_attempts() -> int:
    try:
        return max(1, int(os.environ.get("HIKARI_RETRY", DEFAULT_ATTEMPTS)))
    except ValueError:
        return DEFAULT_ATTEMPTS


def classify(message: str) -> str | None:
    """``"lock"``, ``"unsent"``, ``"ambiguous"`` or None (do not retry)."""
    if _PERMANENT.search(message):
        return None
    for kind, pattern in (("lock", _LOCK), ("unsent", _UNSENT), ("ambiguous", _AMBIGUOUS)):
        if pattern.search(message):
            return kind
    return None


def is_transient(message: str) -> bool:
    return classify(message) in {"unsent", "ambiguous"}


def is_git_network(args) -> bool:
    return bool(args) and args[0] in _GIT_NETWORK


def gh_repeatable(args) -> bool:
    return tuple(args[:2]) in _GH_REPEATABLE


def notify(kind: str, attempt: int, total: int, delay: int) -> None:
    reason = "Git is busy" if kind == "lock" else "Network problem"
    clear = "\r\033[2K" if sys.stderr.isatty() else ""
    print(f"{clear}⚠ {reason}; retry {attempt + 1}/{total} in {delay}s (Ctrl+C to stop)", file=sys.stderr, flush=True)


def run(call, *, safe: bool = True, network: bool = True, done=None, attempts: int | None = None,
        temporary_codes=()) -> subprocess.CompletedProcess:
    """Run ``call()`` (returns a CompletedProcess) again while the failure is worth retrying.

    ``network=False`` retries only Git lock errors. ``done()`` returns True when the change is
    already in place; if it raises, the state is unknown and nothing is repeated.
    """
    total = attempts or max_attempts()
    for number in range(1, total + 1):
        proc = call()
        if proc.returncode == 0:
            return proc
        kind = classify(f"{proc.stderr or ''}\n{proc.stdout or ''}")
        if kind is None and proc.returncode in temporary_codes:
            kind = "ambiguous"
        if kind is None or (kind != "lock" and not network):
            return proc
        if done is not None and kind != "lock":
            try:
                if done():
                    return subprocess.CompletedProcess(proc.args, 0, "", "")
            except Exception:  # cannot verify, so do not repeat
                return proc
        if number == total or (kind == "ambiguous" and not safe and done is None):
            return proc
        delay = 1 if kind == "lock" else min(2 ** number, MAX_DELAY)
        notify(kind, number, total, delay)
        time.sleep(delay)
    return proc
