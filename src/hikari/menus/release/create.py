"""Create a release: pick a version, build notes, tag, push and publish."""
from __future__ import annotations

from ...core.errors import GitError
from ...core.release import SEMVER, build_changelog_notes, build_release_notes, changelog_diagnosis, next_version
from ...core.repo import GitRepo
from ...tracking import success, warning
from ...ui import ask_choice, color, confirm, spinner
from ...ui.theme import BOLD, DIM, GRAY_VALUE, OCEAN_BLUE
from .attachments import collect_attachments, is_sensitive, resolve_attachments, merge_attachments, show_attachments, validate_all
from .notes_preview import release_notes_preview
from .publish import publish_release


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
    flagged = [p.name for p in attachments if is_sensitive(p)]
    if flagged:
        warning("Lampiran mirip kunci/kredensial: " + ", ".join(flagged))
        if yes:
            warning("Release cancelled; --yes never uploads secret-like files. Nothing was changed.")
            return
        if not confirm("Tetap lampirkan ke release?"):
            warning("Release cancelled. Nothing was changed.")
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
    has_remote = repo.has_remote()
    local_tag = repo.tag_exists(target_version)
    remote_tag = has_remote and repo.remote_tag_exists(target_version)
    if has_remote and repo.github_release_exists(target_version):
        warning(f"GitHub Release {target_version} already exists. Refusing to create a duplicate.")
        print(color("    To add files to it: gh release upload " + target_version + " <files...> --clobber", DIM))
        return
    resume = local_tag or remote_tag
    if resume:
        # A previous run created/pushed the tag but never produced the GitHub Release (network drop, etc.).
        if not has_remote:
            warning(f"Tag {target_version} already exists locally. Refusing duplicate/overwrite release.")
            return
        print(f"\n  {color('RESUME', OCEAN_BLUE)}  tag {target_version} exists but has no GitHub Release yet")
        print(f"    local tag: {'yes' if local_tag else 'no'}   remote tag: {'yes' if remote_tag else 'no'}   GitHub Release: missing")
        if local_tag and repo.run("rev-list", "-n", "1", target_version, check=False) != repo.run("rev-parse", "HEAD", check=False):
            warning(f"Tag {target_version} does not point at the current HEAD; the Release will describe the tag, not HEAD.")
        if yes:
            warning(f"Tag {target_version} already exists. Run this release interactively (without --yes) to finish it.")
            return
        if not confirm(f"Finish release {target_version} (push tag if missing + create GitHub Release)? The tag is NOT recreated"):
            warning("Cancelled. No changes were made.")
            return
        if not local_tag:
            warning(f"Tag {target_version} exists only on the remote; fetch it first (git fetch --tags), then retry.")
            return

    if resume:
        previous = repo.run("describe", "--tags", "--abbrev=0", f"{target_version}^", check=False) or None
        range_ = f"{previous}..{target_version}" if previous else target_version
        commits = repo.run("log", range_, "--pretty=format:%s", check=False).splitlines()
    else:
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
        if resume:
            prompt = f"Publish existing tag {target_version} (push if needed + GitHub Release{extra})?"
        else:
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
    if not resume and has_remote and repo.remote() and not repo.head_is_on_remote():
        if yes:
            warning("HEAD has not been pushed to origin. Push the branch first; release cancelled.")
            return
        if not confirm("HEAD belum ada di origin. Push branch dulu?"):
            warning("Release cancelled. No changes were made.")
            return
        try:
            with spinner("Pushing branch"):
                repo.push()
        except GitError as exc:
            warning(f"Could not push branch: {exc} Release cancelled.")
            return
    if not resume:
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
    if not remote_tag:
        try:
            with spinner(f"Pushing tag {target_version}"):
                repo.push_tag(target_version)
        except GitError as exc:
            warning(f"Could not push tag {target_version}: {exc}")
            print(color(f"    The local tag is kept. Run RELEASE → Create again and choose the same version to retry the push.", DIM))
            return
    publish_release(repo, target_version, notes, attachments, interactive=not yes)
