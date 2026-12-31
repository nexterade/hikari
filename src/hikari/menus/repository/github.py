"""Create / connect / change the GitHub origin (never pushes project files)."""
from __future__ import annotations

import re

from ...ui.paint import ask, say
from ...core.errors import GitError
from ...core.repo import GitRepo
from ...tracking import error, set_action_outcome, success, warning
from ...ui import ask_choice, confirm, spinner
from .about import propose


def github_repo_menu(repo) -> None:
    """Configure a GitHub repository without publishing project files implicitly."""
    say("  [1] Create a new GitHub repository")
    say("  [2] Connect an existing GitHub repository URL")
    say("  [3] Change existing origin URL")
    say("  [0] Back")
    choice = ask_choice()
    if choice == "0" or not choice:
        set_action_outcome("CANCELLED", "Returned to dashboard; GitHub repository configuration unchanged")
        return
    if choice not in {"1", "2", "3"}:
        warning("Unknown choice. No changes were made.")
        return

    if not isinstance(repo, GitRepo):
        warning("Initialize Git locally first with [7] REPOSITORY → initialize. No upload has occurred.")
        return

    if repo.has_remote():
        if choice != "3":
            warning(f"An origin remote is already configured: {repo.remote()}")
            warning("Choose [3] to change it explicitly.")
            return
        new_url = ask("  New origin URL: ").strip()
        if not new_url or new_url.startswith("-"):
            warning("Invalid remote URL. No changes were made.")
            return
        if ask(f"  Change origin from {repo.remote()} to {new_url}? [y/N]: ").strip().lower() not in {"y", "yes"}:
            warning("Cancelled. Origin was not changed.")
            return
        repo.run("remote", "set-url", "origin", new_url)
        success("Origin URL updated. No project files were pushed.")
        return
    elif choice == "3":
        warning("No origin is configured to change.")
        return

    if choice == "1":
        name = ask(f"  Repository name [{repo.name}]: ").strip() or repo.name
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name) or name in {".", ".."}:
            warning("Invalid repository name: use letters, digits, dot, dash, underscore (max 100 chars).")
            return
        say("  Visibility: [1] Private (recommended)  [2] Public")
        visibility = ask("  ❯ ").strip()
        if visibility not in {"1", "2"}:
            warning("Cancelled. Choose visibility explicitly; no changes were made.")
            return
        public_flag = "--public" if visibility == "2" else "--private"
        about = None
        if confirm("Suggest About description and Topics from this project's docs?"):
            about = propose(repo, ("", []))
        say("\n  Plan: create GitHub repository and configure origin.")
        if about:
            say("  Repository About will be set during creation; Topics will be applied afterward.")
        say("  Project files will NOT be pushed by this operation.")
        if not confirm("Continue? This creates a repository on GitHub."):
            warning("Cancelled. No remote was created.")
            return
        try:
            args = ["repo", "create", name, public_flag, "--source", str(repo.root), "--remote", "origin"]
            if about and about[0]:
                args.extend(["--description", about[0]])
            with spinner("Checking the name on GitHub"):
                existing = repo.github_repo_url(name)
            if existing:
                warning(f"GitHub already has this repository: {existing}")
                warning("Nothing was created. Use [2] Connect an existing GitHub repository URL.")
                return

            def created() -> bool:
                url = repo.github_repo_url(name)
                if url is None:
                    raise GitError("cannot verify the repository on GitHub")
                if url and not repo.has_remote():
                    repo.run("remote", "add", "origin", url)
                return bool(url)

            # Verify-before-repeat only works when the name was confirmed free beforehand.
            extra = {"done": created} if existing == "" else {}
            with spinner("Creating GitHub repository"):
                result = repo.run_gh(*args, **extra)
            success(result or "GitHub repository created and origin configured.")
            if about and about[1]:
                try:
                    repo.run_gh("repo", "edit", "--add-topic", ",".join(about[1]))
                    success("Repository About and Topics applied to GitHub.")
                except GitError as exc:
                    warning(f"Repository created, but the Topics could not be applied: {exc}")
                    warning("Retry later with [7] REPOSITORY → [3] GitHub About.")
            success("No project commits or files were pushed by HIKARI.")
        except GitError as exc:
            error(f"GitHub repository creation failed: {exc}")
        return

    url = ask("  Existing GitHub repository URL (HTTPS or SSH): ").strip()
    if not (url.startswith("https://github.com/") or url.startswith("git@github.com:")):
        warning("Only a GitHub HTTPS or SSH URL is accepted. No changes were made.")
        return
    if url.endswith(".git"):
        url = url[:-4]
    if not confirm(f"Configure origin as {url}? This does not push files."):
        warning("Cancelled. No changes were made.")
        return
    repo.run("remote", "add", "origin", url)
    success("Origin configured. Use PUSH or SYNC separately when ready to publish.")
