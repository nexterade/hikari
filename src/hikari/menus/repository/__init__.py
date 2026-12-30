"""[7] REPOSITORY: local Git initialization and GitHub repository configuration."""
from __future__ import annotations

from ...ui.paint import say
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, success, warning
from ...ui import ask_choice, confirm, spinner
from ..base import Operation
from ..gitignore import offer_project_gitignore
from .about import update_about
from .github import github_repo_menu

__all__ = ["OPERATION", "github_repo_menu", "repository_hub", "run", "update_about"]


def repository_hub(repo):
    """Combine local Git initialization and GitHub repository configuration."""
    say("  [1] Initialize local Git history (does not upload files)")
    say("  [2] Create/connect/change GitHub repository")
    say("  [3] GitHub About: description and topics")
    say("  [0] Back")
    choice = ask_choice()
    if choice in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to dashboard; repository unchanged")
        return repo
    if choice == "1":
        if isinstance(repo, GitRepo):
            warning("Git is already initialized for this project.")
            return repo
        if not confirm("Initialize Git in this project? This does not delete or upload files."):
            warning("Initialization cancelled. No changes were made.")
            return repo
        with spinner("Initializing local Git repository"):
            new_repo = repo.init_repo()
        success("Git repository initialized locally.")
        offer_project_gitignore(new_repo.root, new_repo.name)
        return new_repo
    if choice == "2":
        github_repo_menu(repo)
        return repo
    if choice == "3":
        update_about(repo)
        return repo
    warning("Unknown choice. No changes were made.")
    return repo


def run(repo):
    return repository_hub(repo)


OPERATION = Operation("7", "REPOSITORY", "Local init, GitHub, About", "REPOSITORY", run,
                      silent_summary="Repository hub returned; no configuration change reported")
