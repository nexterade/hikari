"""Publish the GitHub Release for an already-pushed tag: retry on network errors, then guide recovery."""
from __future__ import annotations

import shlex
import time
from pathlib import Path

from ...ui.paint import say
from ...core.errors import GitError
from ...core.home import hikari_home, project_key
from ...core.repo import GitRepo
from ...tracking import success, warning
from ...ui import ask_choice, color, spinner
from ...ui.theme import DIM

AUTO_ATTEMPTS = 3
TRANSIENT_MARKERS = (
    "timeout", "timed out", "tls handshake", "connection reset", "connection refused", "eof",
    "no such host", "temporary failure", "network is unreachable", "i/o timeout",
    "502", "503", "504", "bad gateway", "service unavailable", "gateway time-out",
)


def is_transient(message: str) -> bool:
    """True for network/GitHub-side hiccups worth retrying (not auth, not 'already exists')."""
    text = message.lower()
    return any(marker in text for marker in TRANSIENT_MARKERS)


def save_notes_file(repo: GitRepo, version: str, notes: str) -> Path:
    """Keep the exact notes outside the repository so a manual recovery command can use them."""
    path = hikari_home() / "release-notes" / project_key(repo.root) / f"{version}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(notes.rstrip() + "\n", encoding="utf-8")
    return path


def recovery_commands(repo: GitRepo, version: str, notes_file: Path | None, assets) -> list[str]:
    files = " ".join(shlex.quote(str(a)) for a in assets)
    notes_arg = f"--notes-file {shlex.quote(str(notes_file))}" if notes_file else "--generate-notes"
    create = f"cd {shlex.quote(str(repo.root))} && gh release create {version} --title {version} {notes_arg} {files}".rstrip()
    lines = [create]
    if assets:
        lines.append(f"# if the Release already exists without files:\ncd {shlex.quote(str(repo.root))} && gh release upload {version} {files} --clobber")
    return lines


def _attempt(repo: GitRepo, version: str, notes: str, assets) -> None:
    """Create the Release, or finish it if a previous attempt created it before failing."""
    try:
        exists = repo.github_release_exists(version)
    except GitError:
        exists = False  # state unknown: try creating; gh refuses duplicates itself
    if exists:
        if assets:
            repo.github_release_upload(version, assets)
        return
    repo.github_release(version, notes, assets)


def _try(repo, version, notes, assets, attempts: int) -> str | None:
    """Run up to ``attempts`` tries; returns the last error text, or None on success."""
    error = ""
    for number in range(1, attempts + 1):
        label = "Publishing GitHub release" + (f" + {len(assets)} attachment(s)" if assets else "")
        if number > 1:
            label += f" (attempt {number}/{attempts})"
        try:
            with spinner(label):
                _attempt(repo, version, notes, assets)
            return None
        except GitError as exc:
            error = str(exc)
            if not is_transient(error):
                return error
            if number < attempts:
                warning(f"Network problem ({error.splitlines()[0][:90]}); retrying in {2 * number}s…")
                time.sleep(2 * number)
    return error


def publish_release(repo: GitRepo, version: str, notes: str, assets, interactive: bool = True) -> bool:
    """Publish after the tag is pushed. Returns True when the Release (and files) are on GitHub."""
    assets = list(assets)
    error = _try(repo, version, notes, assets, AUTO_ATTEMPTS)
    while error is not None:
        warning(f"The tag {version} was pushed, but the GitHub Release failed: {error}")
        try:
            notes_file = save_notes_file(repo, version, notes)
        except OSError:
            notes_file = None
        say(color("  Recover manually (copy & run):", DIM))
        for line in recovery_commands(repo, version, notes_file, assets):
            say(color(f"    {line}", DIM))
        if not interactive:
            return False
        say("\n  [1] Retry now (the tag is NOT recreated)")
        say("  [0] Back")
        if ask_choice() != "1":
            return False
        error = _try(repo, version, notes, assets, 1)
    try:
        verified = repo.github_release_exists(version)
    except GitError:
        verified = False
    success(f"Release published{' and verified by gh' if verified else ' (could not re-verify)'}: {version}")
    if assets:
        say(f"  {len(assets)} attachment(s) uploaded.")
    return True
