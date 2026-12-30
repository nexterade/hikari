"""[11] TROUBLESHOOT: read-only diagnosis for Git repositories and plain local folders."""
from __future__ import annotations

from ..ui.paint import say
from ..core.local import local_troubleshoot_text
from ..core.repo import GitRepo
from ..tracking import set_action_outcome
from ..ui import section
from .base import Operation


def troubleshoot(repo: GitRepo) -> None:
    """Run read-only checks and explain common Git states without mutating history."""
    section("Auto troubleshoot — read-only diagnosis")
    findings = []
    branch = repo.branch()
    remote = repo.remote()
    status = repo.status_porcelain()
    upstream = repo.run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    say(f"Project: {repo.name} | Branch: {branch} | Remote: {remote or '(none)'}")
    if status:
        findings.append(("Working tree has uncommitted changes", "Review STATUS/SCAN; commit or stash important edits before integrating remote changes."))
    else:
        findings.append(("Working tree is clean", "No tracked/untracked changes reported by Git status."))
    if not remote:
        findings.append(("No remote configured", "Use GITHUB REPO to connect a remote. This does not upload files by itself."))
    elif not upstream:
        findings.append(("Branch has no upstream", f"Verify remote branch first. If correct, set it with: git branch --set-upstream-to=origin/{branch} {branch}"))
    else:
        counts = repo.run("rev-list", "--left-right", "--count", f"HEAD...{upstream}", check=False).split()
        if len(counts) == 2 and all(x.isdigit() for x in counts):
            ahead, behind = map(int, counts)
            if ahead and behind:
                findings.append((f"Branches diverged ({ahead} local-only / {behind} remote-only commits)", "Inspect HISTORY / LOG, then choose merge or rebase intentionally. Avoid force-push."))
            elif behind:
                findings.append((f"Local branch is behind by {behind} commit(s)", "Fetch and inspect remote commits before integrating; use PULL after confirming strategy."))
            elif ahead:
                findings.append((f"Local branch is ahead by {ahead} commit(s)", "PUSH can publish saved commits if remote history accepts a fast-forward."))
    if remote:
        head = repo.run("rev-parse", "--verify", "HEAD", check=False)
        remote_head = repo.run("rev-parse", "--verify", f"{upstream}" if upstream else f"refs/remotes/origin/{branch}", check=False)
        if head and remote_head:
            common = repo.run("merge-base", "HEAD", remote_head, check=False)
            if not common:
                findings.append(("Local and remote histories may be unrelated", "Do not force-push. Verify both histories matter, create a backup branch, then consider a deliberate merge with --allow-unrelated-histories."))
    for index, (title, advice) in enumerate(findings, 1):
        say(f"\n[{index}] {title}\n    Next: {advice}")
    say("\nSafety: diagnosis is read-only. HIKARI has not merged, reset, rebased, deleted, or pushed anything.")


def run(repo):
    if isinstance(repo, GitRepo):
        troubleshoot(repo)
        set_action_outcome("SUCCESS", "Read-only Git diagnosis displayed; no repository changes made")
    else:
        section("Auto troubleshoot — local project (read-only)")
        say(local_troubleshoot_text(repo.root))
        set_action_outcome("SUCCESS", "Read-only local diagnosis displayed; nothing was changed")
    return repo


OPERATION = Operation("11", "TROUBLESHOOT", "Read-only diagnostics", "TROUBLESHOOT", run)
