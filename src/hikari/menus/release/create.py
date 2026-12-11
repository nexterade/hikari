"""Create a release: pick a version, build notes, tag, push and publish."""
from __future__ import annotations

from ...core.errors import GitError
from ...core.release import SEMVER, build_changelog_notes, build_release_notes, changelog_diagnosis, next_version
from ...core.repo import GitRepo
from ...tracking import success, warning
from ...ui import ask_choice, color, confirm, spinner
from ...ui.theme import BOLD, DIM, GRAY_VALUE, OCEAN_BLUE
from .attachments import collect_attachments, resolve_attachments, merge_attachments, show_attachments, validate_all
from .notes_preview import release_notes_preview


def parse_version(typed: str) -> str:
    """Validate a SemVer string and return it with a leading ``v``."""
    if not SEMVER.fullmatch(typed):
        raise ValueError(f"invalid semantic version: {typed}")
    return typed if typed.startswith("v") else f"v{typed}"


def release_interactive(
    repo: GitRepo, version: str | None = None, yes: bool = False,
    current: bool = False, custom: bool = False, attach: list[str] | None = None,
) -> None:
    if repo.status_porcelain():
        warning("Working tree has uncommitted changes. Commit or stash them first; release cancelled safely.")
        return
    # Validate --attach files first so a typo cannot fail halfway through publishing.
    attachments: list = []
    try:
        for raw in attach or []:
            attachments = merge_attachments(attachments, resolve_attachments(raw, repo.root))
    except ValueError as exc:
        warning(f"Invalid attachment: {exc} Release cancelled; nothing was changed.")
        return
    local_current, local_source = repo.local_version()
    current_version = local_current
    if current_version:
        print(f"  {color('CURRENT VERSION', DIM)}  {current_version}  {color(f'[{local_source}]', DIM)}")
    else:
        print(f"  {color('CURRENT VERSION', DIM)}  (not detected — first release)")

    if version:
        target_version = version if version.startswith("v") else f"v{version}"
    elif current:
        if not current_version:
            warning("This project has no detected version to release as-is. Choose a first-release version or provide --version.")
            return
        target_version = current_version
    elif custom:
        typed = input("  Custom target version (e.g. v1.2.3): ").strip()
        target_version = parse_version(typed)
    elif yes:
        target_version = next_version(current_version, "patch") if current_version else "v0.1.0"
    else:
        if current_version:
            print(f"\n  [1] Release current version ({current_version})")
            print("  [2] Custom version")
        else:
            print("\n  [1] First release — start at v0.1.0")
            print("  [2] Custom first-release version")
        print("  [0] Cancel")
        choice = ask_choice()
        if choice == "0" or not choice:
            warning("Release cancelled. No changes were made.")
            return
        if choice == "1":
            target_version = current_version or "v0.1.0"
        elif choice == "2":
            typed = input("  Custom version (e.g. v1.2.3): ").strip()
            target_version = parse_version(typed)
        else:
            warning("Unknown choice. Release cancelled.")
            return

    parse_version(target_version)
    if repo.tag_exists(target_version):
        warning(f"Tag {target_version} already exists locally. Refusing duplicate/overwrite release.")
        return
    has_remote = repo.has_remote()
    if has_remote and repo.remote_tag_exists(target_version):
        warning(f"Remote tag {target_version} already exists. Refusing to overwrite remote history.")
        return
    if has_remote and repo.github_release_exists(target_version):
        warning(f"GitHub Release {target_version} already exists. Refusing to create a duplicate.")
        return

    latest_tag = repo.latest_tag()
    commits = repo.commits_since(latest_tag) if latest_tag else repo.run("log", "--pretty=format:%s", check=False).splitlines()
    if not commits:
        warning(f"No commits available for release {target_version}. Nothing to release.")
        return
    notes = build_changelog_notes(repo.root, target_version)
    notes_source = "project changelog"
    if not notes:
        notes = build_release_notes(commits)
        if not notes:
            warning(f"No release notes found for {target_version}, and no commits are available to draft notes from.")
            return
        notes_source = "commit-derived draft (not found in changelog)"
        warning(f"No changelog entry for {target_version}; using a visible draft from {len(commits)} commit(s).")
        for line in changelog_diagnosis(repo.root, target_version):
            print(color(f"    {line}", DIM))

    print(f"\n  {color('CURRENT', DIM)}  {current_version or '(not detected — first release)'}")
    print(f"  {color('TARGET', OCEAN_BLUE)}   {color(target_version, BOLD + GRAY_VALUE)}")
    print(f"  {color('COMMITS', DIM)}  {len(commits)}")
    print(f"  {color('NOTES SOURCE', DIM)}  {notes_source}")
    if not yes:
        selected_notes = release_notes_preview(repo, target_version, notes)
        if selected_notes is None:
            return
        notes = selected_notes
        if has_remote:
            attachments = collect_attachments(repo.root, attachments)
    else:
        print(f"\n{notes}\n")
    if attachments and not has_remote:
        warning("No remote configured; attachments are ignored (nothing is uploaded to GitHub).")
        attachments = []
    if attachments:
        print()
        show_attachments(attachments)
    if has_remote:
        extra = f" + {len(attachments)} attachment(s)" if attachments else ""
        prompt = f"Publish {target_version} from current HEAD (tag + push + GitHub Release{extra})?"
    else:
        prompt = f"Create local tag {target_version} at current HEAD? (no remote configured)"
    if not yes and not confirm(prompt):
        warning("Release cancelled. No changes were made.")
        return

    try:
        attachments = validate_all(attachments)
    except ValueError as exc:
        warning(f"Attachment changed during release preparation: {exc} Release cancelled; nothing was changed.")
        return
    # A release labels the current source snapshot; it must not silently stage/commit
    # unrelated working-tree edits or bump the project's version files.
    if repo.status_porcelain():
        warning("Working tree changed during release preparation. Commit or stash changes; release cancelled safely.")
        return
    if repo.tag_exists(target_version):
        warning(f"Tag {target_version} was created concurrently. No release tag was changed.")
        return
    try:
        with spinner(f"Creating tag {target_version}"):
            repo.tag(target_version)
    except GitError as exc:
        warning(f"Could not create release tag {target_version}: {exc}")
        return
    if not has_remote:
        success(f"Local release tag created: {target_version}")
        warning("No remote configured; GitHub publication skipped.")
        return
    with spinner(f"Pushing tag {target_version}"):
        repo.push_tag(target_version)
    try:
        with spinner("Publishing GitHub release" + (f" + {len(attachments)} attachment(s)" if attachments else "")):
            repo.github_release(target_version, notes, attachments)
    except GitError as exc:
        warning(f"The tag {target_version} was pushed, but the GitHub Release failed: {exc}")
        print(color(f"    Recover: gh release create {target_version} --title {target_version} --notes-file <notes.md> <files...>", DIM))
        print(color(f"    or, if the Release exists without files: gh release upload {target_version} <files...>", DIM))
        return
    success(f"Release published and verified by gh: {target_version}")
    if attachments:
        print(f"  {len(attachments)} attachment(s) uploaded.")
