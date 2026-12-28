"""Create / connect / change the GitHub origin (never pushes project files)."""
from __future__ import annotations

import re

from ...core.errors import GitError
from ...core.profile import generate_repository_profile
from ...core.repo import GitRepo
from ...tracking import error, set_action_outcome, success, warning
from ...ui import ask_choice, confirm, section, spinner


def github_repo_menu(repo) -> None:
    """Configure a GitHub repository without publishing project files implicitly."""
    print("  [1] Create a new GitHub repository")
    print("  [2] Connect an existing GitHub repository URL")
    print("  [3] Change existing origin URL")
    print("  [0] Back")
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
        new_url = input("  New origin URL: ").strip()
        if not new_url or new_url.startswith("-"):
            warning("Invalid remote URL. No changes were made.")
            return
        if input(f"  Change origin from {repo.remote()} to {new_url}? [y/N]: ").strip().lower() not in {"y", "yes"}:
            warning("Cancelled. Origin was not changed.")
            return
        repo.run("remote", "set-url", "origin", new_url)
        success("Origin URL updated. No project files were pushed.")
        return
    elif choice == "3":
        warning("No origin is configured to change.")
        return

    if choice == "1":
        name = input(f"  Repository name [{repo.name}]: ").strip() or repo.name
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name) or name in {".", ".."}:
            warning("Invalid repository name: use letters, digits, dot, dash, underscore (max 100 chars).")
            return
        print("  Visibility: [1] Private (recommended)  [2] Public")
        visibility = input("  ❯ ").strip()
        if visibility not in {"1", "2"}:
            warning("Cancelled. Choose visibility explicitly; no changes were made.")
            return
        public_flag = "--public" if visibility == "2" else "--private"
        profile = None
        if confirm("Generate About description and Topics from local project files?"):
            profile = generate_repository_profile(repo.root)
            section("Repository Profile Generator — preview")
            print(f"  Source: {profile['source']}")
            print(f"  About:  {profile['description']}")
            print(f"  Topics: {', '.join(profile['topics'])}")
            print("  These suggestions are deterministic; no AI service or network lookup is used.")
            if confirm("Use this profile? You can edit the About text now."):
                edited = input("  About description [ENTER keeps suggestion]: ").strip()
                if edited:
                    profile["description"] = edited[:300]
            else:
                profile = None
        print("\n  Plan: create GitHub repository and configure origin.")
        if profile:
            print("  Repository About will be set during creation; Topics will be applied afterward.")
        print("  Project files will NOT be pushed by this operation.")
        if not confirm("Continue? This creates a repository on GitHub."):
            warning("Cancelled. No remote was created.")
            return
        try:
            args = ["repo", "create", name, public_flag, "--source", str(repo.root), "--remote", "origin"]
            if profile:
                args.extend(["--description", str(profile["description"])])
            with spinner("Creating GitHub repository"):
                result = repo.run_gh(*args)
            success(result or "GitHub repository created and origin configured.")
            if profile:
                try:
                    for topic in profile["topics"]:
                        repo.run_gh("repo", "edit", "--add-topic", str(topic))
                    success("Repository About and Topics applied to GitHub.")
                except GitError as exc:
                    warning(f"Repository created, but some Topics could not be applied: {exc}")
                    warning("You can add them later in GitHub repository Settings.")
            success("No project commits or files were pushed by HIKARI.")
        except GitError as exc:
            error(f"GitHub repository creation failed: {exc}")
        return

    url = input("  Existing GitHub repository URL (HTTPS or SSH): ").strip()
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
