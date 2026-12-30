"""[10] GIT GUIDE: plain-language Git/GitHub concepts and what each HIKARI button does."""
from __future__ import annotations

from ..ui.paint import say
from ..tracking import set_action_outcome
from ..ui import section
from .base import Operation


def git_guide_text() -> str:
    """Return beginner-friendly explanations of common Git/GitHub concepts."""
    return "\n".join([
        "\nGIT GUIDE — PLAIN LANGUAGE", "=" * 64,
        "Git is a history/snapshot tool for your project. GitHub is a website that can host that history.",
        "You can use HIKARI in Local Mode before initializing Git; local files stay on this device.",
        "",
        "CORE IDEAS",
        "  Repository (repo)  A project folder whose changes Git tracks.",
        "  Working tree        The files as they look right now on your device.",
        "  Stage               Choose which changes should go into the next commit.",
        "  Commit              Save a named snapshot in local Git history. A commit does not upload files.",
        "  Branch              A separate line of work, useful for trying changes safely.",
        "  Remote / origin     A named link to another copy of the repository, often on GitHub.",
        "  Pull                Bring remote commits into your local branch; it can change local files.",
        "  Push                Send already-saved local commits to the remote. It does not mean 'save'.",
        "  Sync                HIKARI workflow to reconcile remote/local state and optionally commit/push.",
        "  Tag                 A named pointer to a particular commit, often used for a version.",
        "  Release             A published version announcement/package, often built around a tag and notes.",
        "  Pull Request (PR)   A proposal to merge one branch into another for review. A Pull Request is different from PULL, which brings remote commits into your local branch.",
        "  Merge               Combine changes from branches.",
        "  Clone               Download a repository to create a local copy for the first time.",
        "  .gitignore          Rules telling Git which untracked files it should usually ignore.",
        "",
        "WHAT HIKARI'S BUTTONS DO",
        "  STATUS              Explain current project/repository health and recent HIKARI actions.",
        "  SCAN                Inspect file inventory and report detected changes/metadata.",
        "  PULL                Get changes from the configured remote; requires Git + remote.",
        "  PUSH                Publish local commits; dirty files require an explicit choice to commit first.",
        "  SYNC                Guided local/remote synchronization; review the summary before confirming.",
        "  RELEASE             Mark a version with a tag and, when possible, publish a GitHub Release.",
        "  FORCE SYNC          Reset local state to origin and may delete local/untracked work. High risk.",
        "  .GITIGNORE          Preview/create ignore rules; existing files are preserved.",
        "  INIT REPO           Start Git tracking locally. This does not upload anything.",
        "  GITHUB REPO         Create/connect a GitHub repository; this alone does not push project files.",
        "  RELEASE & MANAGER   Create releases or manage GitHub Releases and local/remote tags.",
        "  UNDO / REDO         Undo a commit by adding a revert commit; file restore can discard edits.",
        "",
        "BEGINNER SAFETY TIPS",
        "  • Commit is a local save point; push is the step that sends commits to a remote.",
        "  • Pull Request is a review/merge proposal; PULL downloads changes into your local branch.",
        "  • A tag is a Git label; a GitHub Release is a release page that can use that tag.",
        "  • Read paths and confirmation prompts. Cancel if you do not understand the impact.",
        "  • FORCE SYNC can discard work. Make a backup or commit important changes first.",
        "  • HIKARI does not store GitHub credentials; GitHub actions use the installed gh tool.",
        "=" * 64,
    ])


def git_guide() -> None:
    section("Git guide for beginners")
    say(git_guide_text())


def run(repo):
    git_guide()
    set_action_outcome("SUCCESS", "Read-only Git Guide displayed")
    return repo


OPERATION = Operation("10", "GIT GUIDE", "Learn Git and GitHub", "GIT GUIDE", run)
