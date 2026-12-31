"""GitRepo: a thin, explicit wrapper around the ``git`` / ``gh`` command lines."""
from __future__ import annotations

import json
import subprocess
from contextlib import nullcontext
from pathlib import Path

from . import retry
from .errors import GitError
from .progress import gh_label, git_label, waiting
from .fsutil import inventory_lines
from .porcelain import change_icon, count_changes, parse_porcelain
from .versioning import detect_local_version


class GitRepo:
    def __init__(self, path: Path):
        self.root = path.expanduser().resolve()
        if not (self.root / ".git").exists():
            raise GitError(f"not a Git repository: {self.root}")
        # The .git marker is sufficient for construction; subprocess validation is lazy.

    @property
    def name(self) -> str:
        return self.root.name

    def local_version(self) -> tuple[str | None, str | None]:
        """Read version metadata from the project, never from Git tags."""
        return detect_local_version(self.root)

    def run(self, *args: str, check: bool = True, strip: bool = True) -> str:
        label = git_label(args)
        with waiting(label) if label else nullcontext():
            proc = retry.run(
                lambda: subprocess.run(["git", *args], cwd=self.root, text=True, capture_output=True),
                network=retry.is_git_network(args),
            )
        if check and proc.returncode:
            detail = proc.stderr.strip() or proc.stdout.strip() or "git command failed"
            raise GitError(detail)
        return proc.stdout.strip() if strip else proc.stdout

    def run_gh(self, *args: str, done=None) -> str:
        safe = retry.gh_repeatable(args)
        # "release create" is retried by the publisher, which first checks what already exists.
        attempts = 1 if args[:2] == ("release", "create") else None
        with waiting(gh_label(args)):
            proc = retry.run(
                lambda: subprocess.run(["gh", *args], cwd=self.root, text=True, capture_output=True),
                safe=safe, done=done, attempts=attempts,
            )
        if proc.returncode:
            detail = proc.stderr.strip() or proc.stdout.strip() or "gh command failed"
            if not safe and done is None and args[:2] != ("release", "create") and retry.classify(detail) == "ambiguous":
                detail += "\nThe request may have reached GitHub. Check there before repeating it."
            raise GitError(detail)
        return proc.stdout.strip()

    def github_repo_url(self, name: str) -> str | None:
        """URL of your GitHub repository ``name``, ``""`` when it does not exist, None when unknown."""
        try:
            proc = retry.run(lambda: subprocess.run(
                ["gh", "repo", "view", name, "--json", "url"], cwd=self.root, text=True, capture_output=True))
            if proc.returncode:
                return "" if "could not resolve to a repository" in proc.stderr.lower() else None
            return str(json.loads(proc.stdout)["url"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def branch(self) -> str:
        return self.run("branch", "--show-current") or "(detached)"

    def remote(self) -> str:
        return self.run("remote", "get-url", "origin", check=False)

    def has_remote(self) -> bool:
        return bool(self.remote())

    def upstream(self) -> str:
        """Configured upstream (e.g. ``origin/main``) or an empty string."""
        return self.run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)

    def ahead_behind(self, upstream: str | None = None) -> tuple[int, int] | None:
        """(ahead, behind) versus the upstream, or None when it cannot be determined."""
        upstream = self.upstream() if upstream is None else upstream
        if not upstream:
            return None
        raw = self.run("rev-list", "--left-right", "--count", f"HEAD...{upstream}", check=False).split()
        if len(raw) == 2 and all(value.isdigit() for value in raw):
            return int(raw[0]), int(raw[1])
        return None

    def status_porcelain(self) -> str:
        return self.run("status", "--porcelain=v1", "-z", strip=False)

    def status_text(self) -> str:
        version, source = self.local_version()
        head = self.run("log", "-1", "--format=%h %s", check=False) or "(no commits yet)"
        upstream = self.run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False) or "(not configured)"
        dirty = self.status_porcelain()
        entries = parse_porcelain(dirty)
        counts = count_changes(entries)
        out = ["\nPROJECT STATUS", "=" * 56, f"  Project       {self.name}", *inventory_lines(self.root),
               f"  Git branch    {self.branch()}", f"  Remote        {self.remote() or '(not configured)'}",
               f"  Upstream      {upstream}", f"  Working tree  {'DIRTY' if entries else 'CLEAN'} ({len(entries)} changed path(s))",
               f"  Version       {version or '(not detected)'}" + (f" ({source})" if source else ""),
               f"  Last commit   {head}", "", "CHANGE COUNTS",
               f"  Modified      {counts['modified']}", f"  Added         {counts['added']}",
               f"  Deleted       {counts['deleted']}", f"  Untracked     {counts['untracked']}"]
        if upstream != "(not configured)":
            counts_text = self.run("rev-list", "--left-right", "--count", f"HEAD...{upstream}", check=False).split()
            if len(counts_text) == 2 and all(x.isdigit() for x in counts_text):
                out.append(f"  Ahead/behind  {counts_text[0]} ahead / {counts_text[1]} behind")
        return "\n".join(out)

    def undo_last_commit(self) -> str:
        """Safely undo the latest commit by creating a revert commit.

        Requires a clean working tree; never rewrites shared history.
        """
        if self.status_porcelain():
            raise GitError("Undo requires a clean working tree. Commit or save local changes first.")
        if self.run("rev-parse", "--verify", "HEAD", check=False) == "":
            raise GitError("There is no commit to undo.")
        subject = self.run("log", "-1", "--pretty=%s")
        self.run("revert", "--no-edit", "HEAD")
        return subject

    def redo_last_undo(self) -> str:
        """Redo an undo by reverting the current HEAD when it is a revert commit."""
        if self.status_porcelain():
            raise GitError("Redo requires a clean working tree. Commit or save local changes first.")
        subject = self.run("log", "-1", "--pretty=%s", check=False)
        if not subject.lower().startswith("revert "):
            raise GitError("No immediately preceding undo/revert commit was detected at HEAD.")
        self.run("revert", "--no-edit", "HEAD")
        return subject

    def tracked_worktree_changes(self) -> list[str]:
        """List tracked files with unstaged worktree changes (safe restore candidates)."""
        raw = self.run("diff", "--name-only")
        return [line for line in raw.splitlines() if line]

    def restore_tracked_worktree_file(self, relative_path: str) -> None:
        """Discard unstaged changes to one tracked file after caller confirmation."""
        candidate = Path(relative_path)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise GitError("Refusing unsafe file path; choose a tracked path inside this repository.")
        tracked = set(self.run("diff", "--name-only").splitlines())
        if relative_path not in tracked:
            raise GitError("File has no unstaged tracked changes. Staged and untracked files are not discarded here.")
        self.run("restore", "--worktree", "--", relative_path)

    def scan_text(self) -> str:
        raw = self.status_porcelain()
        entries = parse_porcelain(raw)
        lines = [f"{change_icon(code)} {path}" + (f" ← {original}" if original else "") for code, path, original in entries]
        change_counts = count_changes(entries)
        counts = change_counts
        version, source = self.local_version()
        head = self.run("log", "-1", "--format=%h %s", check=False) or "(no commits yet)"
        out = ["\nREPOSITORY FILE SCAN", "=" * 56, *inventory_lines(self.root),
               f"  Git branch    {self.branch()}", f"  Remote        {self.remote() or '(not configured)'}",
               f"  Version       {version or '(not detected)'}" + (f" ({source})" if source else ""),
               f"  Last commit   {head}", f"  Changed files  {len(entries)}", "", "CHANGE SUMMARY",
               f"  Modified      {counts['modified']}", f"  Added         {counts['added']}",
               f"  Deleted       {counts['deleted']}", f"  Untracked     {counts['untracked']}", "", "CHANGED PATHS"]
        out.extend(f"  {line}" for line in lines) if lines else out.append("  ✓ No tracked or untracked changes detected.")
        return "\n".join(out)

    def add_all(self) -> None:
        self.run("add", "-A")

    def commit(self, message: str) -> None:
        self.run("commit", "-m", message)

    def require_branch(self) -> str:
        branch = self.branch()
        if branch == "(detached)":
            raise GitError("HEAD is detached. Switch to a branch first (git switch <branch>).")
        return branch

    def push(self) -> None:
        if not self.has_remote():
            raise GitError("No origin remote configured. PUSH requires a remote.")
        branch = self.require_branch()
        flags = () if self.upstream() else ("-u",)
        self.run("push", *flags, "origin", branch)

    def pull(self) -> str:
        branch = self.require_branch()
        if not self.upstream():
            raise GitError(f"Branch '{branch}' has no upstream yet. PUSH once to set it.")
        return self.run("pull", "--ff-only")

    def fetch(self) -> None:
        self.run("fetch", "origin")

    def tracking_ref(self) -> str:
        """Upstream, else origin/<branch> when it exists, else an empty string."""
        upstream = self.upstream()
        if upstream:
            return upstream
        ref = f"origin/{self.branch()}"
        return ref if self.run("rev-parse", "--verify", "-q", ref, check=False) else ""

    def rebase(self, onto: str) -> None:
        """Rebase onto ``onto``; on conflict abort so the branch is left as it was."""
        try:
            self.run("rebase", onto)
        except GitError as exc:
            self.run("rebase", "--abort", check=False)
            raise GitError(f"Rebase hit a conflict and was aborted; your commits are unchanged.\n{exc}") from None

    def head_is_on_remote(self) -> bool:
        return bool(self.run("branch", "-r", "--contains", "HEAD", check=False))

    def force_sync_preview(self) -> dict[str, list[str]]:
        branch = self.require_branch()
        if not self.run("rev-parse", "--verify", "-q", f"origin/{branch}", check=False):
            raise GitError(f"origin/{branch} does not exist; nothing to force-sync to.")
        return {
            "commits": self.run("log", f"origin/{branch}..HEAD", "--pretty=format:%h %s", check=False).splitlines(),
            "changes": [path for _c, path, _o in parse_porcelain(self.status_porcelain())],
        }

    def backup_state(self, stamp: str) -> list[str]:
        """Keep HEAD and all uncommitted work recoverable; return the restore commands."""
        steps = []
        if self.run("rev-parse", "--verify", "-q", "HEAD", check=False):
            ref = f"refs/hikari/backup/{stamp}"
            self.run("update-ref", ref, "HEAD")
            steps.append(f"git branch recovered-{stamp} {ref}")
        if self.status_porcelain():
            self.run("stash", "push", "--include-untracked", "-m", f"hikari-force-sync-{stamp}")
            steps.append("git stash list   &&   git stash pop")
        return steps

    def force_sync(self) -> None:
        branch = self.require_branch()
        self.run("reset", "--hard", f"origin/{branch}")
        self.run("clean", "-fd")

    def latest_tag(self) -> str | None:
        tag = self.run("describe", "--tags", "--abbrev=0", check=False)
        return tag or None

    def commits_since(self, tag: str) -> list[str]:
        return self.run("log", f"{tag}..HEAD", "--pretty=format:%s", check=False).splitlines()

    def tag_exists(self, version: str) -> bool:
        return bool(self.run("tag", "--list", version))

    def remote_tag_exists(self, version: str) -> bool:
        """Check remote tag state without confusing transport errors with absence.

        A successful ``ls-remote`` with empty output means the tag is absent.
        Any command failure (authentication, DNS, network, or remote error) is
        raised as GitError so destructive callers fail closed with an accurate
        explanation instead of treating unknown state as a missing tag.
        """
        if not self.has_remote():
            raise GitError("No origin remote configured; cannot verify remote tag state.")
        return bool(self.run("ls-remote", "--tags", "--refs", "origin", f"refs/tags/{version}"))

    def github_release_exists(self, version: str) -> bool:
        """Return whether gh can find an existing release; fail closed if state is unknown."""
        try:
            proc = retry.run(lambda: subprocess.run(
                ["gh", "release", "view", version], cwd=self.root, text=True, capture_output=True))
        except FileNotFoundError as exc:
            raise GitError("GitHub CLI 'gh' is not installed; cannot safely verify release state.") from exc
        if proc.returncode == 0:
            return True
        detail = (proc.stderr or proc.stdout).lower()
        if "not found" in detail or "release not found" in detail:
            return False
        raise GitError((proc.stderr or proc.stdout).strip() or "Unable to verify GitHub Release state.")

    def tag(self, version: str) -> None:
        if self.tag_exists(version):
            raise GitError(f"Tag {version} already exists locally. Refusing to overwrite it.")
        self.run("tag", "-a", version, "-m", f"Release {version}")

    def push_tag(self, version: str) -> None:
        self.run("push", "origin", version)

    def github_release(self, version: str, notes: str, assets=()) -> None:
        """Create a GitHub Release; ``assets`` are absolute file paths uploaded with it."""
        self.run_gh("release", "create", version, "--title", version, "--notes", notes,
                    *(str(Path(a).resolve()) for a in assets))

    def github_release_upload(self, version: str, assets) -> None:
        """Add files to an existing Release (replacing same-named assets from a failed attempt)."""
        self.run_gh("release", "upload", version, *(str(Path(a).resolve()) for a in assets), "--clobber")

    def github_releases(self) -> list[dict[str, object]]:
        """List GitHub Releases with stable fields; fail closed on API/CLI errors."""
        raw = self.run_gh(
            "release", "list", "--limit", "100",
            "--json", "tagName,name,isDraft,isPrerelease,publishedAt",
        )
        try:
            data = json.loads(raw or "[]")
        except json.JSONDecodeError as exc:
            raise GitError("GitHub CLI returned invalid release-list JSON.") from exc
        if not isinstance(data, list):
            raise GitError("GitHub CLI returned an unexpected release-list response.")
        return [item for item in data if isinstance(item, dict)]

    def github_release_details(self, version: str) -> str:
        return self.run_gh("release", "view", version)

    def delete_github_release(self, version: str) -> None:
        """Delete the GitHub Release object only; tags are deliberately untouched."""
        self.run_gh("release", "delete", version, "--yes",
                    done=lambda: not self.github_release_exists(version))

    def local_tags(self) -> list[str]:
        return self.run("tag", "--list").splitlines()

    def delete_local_tag(self, version: str) -> None:
        if not self.tag_exists(version):
            raise GitError(f"Local tag {version} does not exist.")
        self.run("tag", "-d", version)

    def delete_remote_tag(self, version: str) -> None:
        if not self.has_remote():
            raise GitError("No origin remote configured; cannot delete a remote tag.")
        if not self.remote_tag_exists(version):
            raise GitError(f"Remote tag {version} does not exist.")
        with waiting("Deleting remote tag"):
            proc = retry.run(
                lambda: subprocess.run(["git", "push", "origin", "--delete", version], cwd=self.root,
                                       text=True, capture_output=True),
                done=lambda: not self.remote_tag_exists(version),
            )
        if proc.returncode:
            raise GitError(proc.stderr.strip() or proc.stdout.strip() or "git command failed")
