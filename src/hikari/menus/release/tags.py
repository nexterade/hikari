"""Release & tag manager: merged local / origin / GitHub Release inventory."""
from __future__ import annotations

from ...core.errors import GitError
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, success, warning
from ...ui import ask_choice, color, confirm
from ...ui.theme import PROMPT


def release_tag_inventory(repo: GitRepo) -> tuple[list[dict[str, object]], list[str]]:
    """Merge local tags, origin tags, and GitHub Release tags without hiding partial failures."""
    inventory: dict[str, dict[str, object]] = {}
    issues: list[str] = []

    try:
        for tag in repo.local_tags():
            if tag:
                inventory.setdefault(tag, {"tag": tag, "local": False, "remote": False, "release": None})
                inventory[tag]["local"] = True
    except GitError as exc:
        issues.append(f"Local tags unavailable: {exc}")

    if repo.has_remote():
        try:
            raw = repo.run("ls-remote", "--tags", "--refs", "origin")
            for line in raw.splitlines():
                parts = line.split(None, 1)
                if len(parts) != 2:
                    continue
                tag_ref = parts[1].strip()
                if tag_ref.startswith("refs/tags/"):
                    tag = tag_ref[len("refs/tags/"):]
                    inventory.setdefault(tag, {"tag": tag, "local": False, "remote": False, "release": None})
                    inventory[tag]["remote"] = True
        except GitError as exc:
            issues.append(f"Remote tags unavailable: {exc}")
        try:
            releases = repo.github_releases()
            for release in releases:
                tag = str(release.get("tagName") or "").strip()
                if not tag:
                    continue
                inventory.setdefault(tag, {"tag": tag, "local": False, "remote": False, "release": None})
                inventory[tag]["release"] = release
        except GitError as exc:
            issues.append(f"GitHub Releases unavailable: {exc}")
    else:
        issues.append("No origin remote configured; showing local tags only.")

    return [inventory[tag] for tag in sorted(inventory, key=str.casefold)], issues


def release_tag_details(repo: GitRepo, item: dict[str, object]) -> None:
    tag = str(item["tag"])
    release = item.get("release")
    print("\n  TAG DETAILS")
    print(f"  Tag             : {tag}")
    print(f"  Local           : {'yes' if item.get('local') else 'no'}")
    print(f"  Remote origin   : {'yes' if item.get('remote') else 'no'}")
    print(f"  GitHub Release  : {'yes' if release else 'no'}")
    if item.get("local"):
        try:
            sha = repo.run("rev-parse", f"refs/tags/{tag}^{{}}")
            subject = repo.run("log", "-1", "--format=%s", f"refs/tags/{tag}^{{}}")
            date = repo.run("log", "-1", "--format=%cI", f"refs/tags/{tag}^{{}}")
            print(f"  Commit          : {sha[:12]}")
            print(f"  Commit date     : {date}")
            print(f"  Commit subject  : {subject}")
            annotation = repo.run("for-each-ref", "--format=%(contents:subject)", f"refs/tags/{tag}", check=False)
            if annotation:
                print(f"  Tag annotation  : {annotation}")
        except GitError as exc:
            warning(f"Could not read local tag details: {exc}")
    if isinstance(release, dict):
        status = "draft" if release.get("isDraft") else ("prerelease" if release.get("isPrerelease") else "published")
        print(f"  Release name    : {release.get('name') or tag}")
        print(f"  Release status  : {status}")
        print(f"  Published       : {release.get('publishedAt') or 'unknown'}")
    print("\n  [1] Refresh details")
    print("  [2] View GitHub Release")
    print("  [3] Delete GitHub Release")
    print("  [4] Delete local Git tag")
    print("  [5] Delete remote Git tag")
    print("  [6] Compare local and remote")
    print("  [0] Back")
    action = ask_choice()
    if action in {"", "0"}:
        set_action_outcome("CANCELLED", "Returned to tag list; no tag action performed")
        return
    if action == "1":
        refreshed, issues = release_tag_inventory(repo)
        match = next((candidate for candidate in refreshed if candidate["tag"] == tag), None)
        if match:
            release_tag_details(repo, match)
        else:
            warning(f"Tag {tag} is no longer present in the available sources.")
        for issue in issues:
            warning(issue)
    elif action == "2":
        if not release:
            warning(f"No GitHub Release exists for tag {tag}.")
        else:
            try:
                print(repo.github_release_details(tag))
            except GitError as exc:
                warning(f"Could not load GitHub Release details: {exc}")
    elif action == "3":
        if not release:
            warning(f"No GitHub Release exists for tag {tag}; nothing to delete.")
        else:
            warning(f"This deletes the GitHub Release object for {tag}; Git tags remain untouched.")
            if confirm(f"Permanently delete GitHub Release {tag}?"):
                try:
                    repo.delete_github_release(tag)
                    success(f"GitHub Release deleted: {tag}. Git tags were not changed.")
                except GitError as exc:
                    warning(f"GitHub Release deletion failed: {exc}")
            else:
                warning("Delete cancelled. No changes were made.")
    elif action in {"4", "5"}:
        scope = "local" if action == "4" else "remote origin"
        exists = bool(item.get("local")) if action == "4" else bool(item.get("remote"))
        if not exists:
            warning(f"Tag {tag} does not exist in {scope}.")
        else:
            warning(f"This permanently deletes the {scope} Git tag {tag}; it does not delete release assets/notes.")
            if confirm(f"Delete {scope} tag {tag}?"):
                try:
                    (repo.delete_local_tag if action == "4" else repo.delete_remote_tag)(tag)
                    success(f"Deleted {scope} tag: {tag}")
                except GitError as exc:
                    warning(f"Could not delete {scope} tag {tag}: {exc}")
            else:
                warning("Delete cancelled. No changes were made.")
    elif action == "6":
        print(f"  Local tag : {'present' if item.get('local') else 'absent'}")
        print(f"  Remote tag: {'present' if item.get('remote') else 'absent'}")
        print(f"  Release   : {'present' if release else 'absent'}")
    else:
        warning("Unknown choice. No changes were made.")


def release_manager(repo: GitRepo) -> None:
    """Browse a merged local/remote tag inventory and manage each selected tag."""
    while True:
        tags, issues = release_tag_inventory(repo)
        print("  ◆ RELEASE & TAG MANAGER ◆")
        if not tags:
            warning("No tags found in the available sources.")
        else:
            for index, item in enumerate(tags, 1):
                sources = []
                if item.get("local"):
                    sources.append("LOCAL")
                if item.get("remote"):
                    sources.append("REMOTE")
                if item.get("release"):
                    sources.append("GITHUB RELEASE")
                print(f"  [{index}] {item['tag']}  •  {' + '.join(sources) if sources else 'SOURCE UNKNOWN'}")
        for issue in issues:
            warning(issue)
        print("  [R] Refresh tag list")
        print("  [0] Back")
        choice = input(color("\n  ❯ Choose tag: ", PROMPT)).strip()
        if choice in {"", "0"}:
            return
        if choice.lower() == "r":
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(tags)):
            warning("Invalid selection. No changes were made.")
            return
        release_tag_details(repo, tags[int(choice) - 1])
        return
