"""A hook that lets the UI animate slow Git/GitHub calls while ``core`` stays UI-free."""
from __future__ import annotations

from contextlib import nullcontext

_factory = None


def set_hook(factory) -> None:
    """``factory(label)`` returns a context manager shown while a slow call runs."""
    global _factory
    _factory = factory


def waiting(label: str):
    return _factory(label) if _factory else nullcontext()


_GIT = {"push": "Uploading to origin", "pull": "Downloading from origin", "fetch": "Fetching origin",
        "ls-remote": "Checking origin"}
_GH = {"repo": "Contacting GitHub repository", "release": "Contacting GitHub Releases",
       "run": "Contacting GitHub Actions", "workflow": "Contacting GitHub workflows"}


def git_label(args) -> str | None:
    return _GIT.get(args[0]) if args else None


def gh_label(args) -> str:
    return _GH.get(args[0] if args else "", "Contacting GitHub")
