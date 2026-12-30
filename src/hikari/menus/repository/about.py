"""GitHub About: description and topics proposed from the project, reviewed, then applied."""
from __future__ import annotations

import json
import re

from ...ui.paint import ask, say
from ...core.about import MAX_DESCRIPTION, MAX_TOPICS, Topic, normalize_topic, propose_description, propose_topics, shorten
from ...core.errors import GitError
from ...core.journal import note
from ...core.repo import GitRepo
from ...tracking import set_action_outcome, success, warning
from ...ui import color, confirm, section, spinner
from ...ui.theme import ACCENT, BOLD, DIM, VALUE_WHITE

_SLUG = re.compile(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")


def github_slug(url: str) -> str | None:
    match = _SLUG.search(url.strip())
    return f"{match.group(1)}/{match.group(2)}" if match else None


def _gh(repo: GitRepo, *args: str) -> str:
    try:
        return repo.run_gh(*args)
    except FileNotFoundError:
        raise GitError("GitHub CLI 'gh' is not installed. Termux: pkg install gh, then: gh auth login") from None


def fetch_about(repo: GitRepo, slug: str) -> tuple[str, list[str]]:
    raw = _gh(repo, "repo", "view", slug, "--json", "description,repositoryTopics")
    try:
        data = json.loads(raw)
        topics = [item["name"] for item in data.get("repositoryTopics") or []]
        return str(data.get("description") or ""), topics
    except (ValueError, KeyError, TypeError, AttributeError):
        raise GitError("GitHub CLI returned an unexpected response for the repository About.") from None


def choose_description(current: str, suggested: str, source: str) -> str:
    section("Description")
    if current:
        say(f"  Current  : {color(current, DIM)}")
    if suggested:
        say(f"  Suggested: {color(suggested, BOLD + VALUE_WHITE)}")
        say(f"             {color('from ' + source, DIM)}")
    else:
        warning("No description found in the project docs. Type one, or press ENTER to skip.")
    keep = " / [k] keep current" if current and suggested else ""
    default = "use suggestion" if suggested else "keep current"
    raw = ask(f"  [ENTER] {default}{keep} / or type your own: ").strip()
    if keep and raw.lower() == "k":
        return current
    if not raw:
        return suggested or current
    return shorten(raw, MAX_DESCRIPTION)


def choose_topics(proposal: list[Topic], current: list[str]) -> list[str]:
    """Checklist. Topics already on GitHub start checked, so nothing is removed silently."""
    reasons = {topic.name: topic.reason for topic in proposal}
    names = list(dict.fromkeys([*current, *reasons]))
    checked = set(current)
    for topic in proposal:
        if topic.selected and len(checked) < MAX_TOPICS:
            checked.add(topic.name)
    section("Topics")
    while True:
        for number, name in enumerate(names, 1):
            box = color("[x]", ACCENT) if name in checked else color("[ ]", DIM)
            label = color(name, BOLD + VALUE_WHITE) if name in checked else color(name, DIM)
            why = reasons.get(name, "added by you")
            if name in current:
                why = "on GitHub" + (f", {reasons[name]}" if name in reasons else "")
            say(f"  {number:>2} {box} {label}  {color(why, DIM)}")
        say(color(f"  {len(checked)}/{MAX_TOPICS} selected", DIM))
        say("  Numbers toggle (2 5 7) · a = all · n = none · ENTER = done")
        say("  Add your own: type or paste names, e.g. termux android or #hikari #git")
        raw = ask("  ❯ ").strip()
        if not raw:
            if len(checked) <= MAX_TOPICS:
                return [name for name in names if name in checked]
            warning(f"GitHub allows {MAX_TOPICS} topics. Uncheck {len(checked) - MAX_TOPICS}.")
            continue
        for token in re.split(r"[,\s]+|(?=#)", raw):
            if not token:
                continue
            if token.lower() == "a":
                checked = set(names)
            elif token.lower() == "n":
                checked = set()
            elif token.isdigit():
                if 1 <= int(token) <= len(names):
                    checked ^= {names[int(token) - 1]}
                else:
                    warning(f"Ignored: {token} is not in the list")
            else:
                name = normalize_topic(token)
                if not name or (len(name) < 2 and token[0] not in "#+"):
                    warning(f"Ignored: {token}")
                    continue
                if name not in names:
                    names.append(name)
                checked.add(name)


def report(before: tuple[str, list[str]], after: tuple[str, list[str]]) -> None:
    section("Before → After")
    say(color("  BEFORE", DIM))
    say(color(f"    Description: {before[0] or '(empty)'}", DIM))
    say(color(f"    Topics     : {', '.join(before[1]) or '(none)'}", DIM))
    say(color("  AFTER", ACCENT))
    say(f"    Description: {after[0] or '(empty)'}")
    say(f"    Topics     : {', '.join(after[1]) or '(none)'}")
    added = [t for t in after[1] if t not in before[1]]
    removed = [t for t in before[1] if t not in after[1]]
    say(f"    Added      : {', '.join(added) or '-'}")
    say(f"    Removed    : {', '.join(removed) or '-'}")


def propose(repo, current: tuple[str, list[str]]) -> tuple[str, list[str]]:
    """Interactive review of description then topics, followed by the before/after report."""
    description, source = propose_description(repo.root)
    new_description = choose_description(current[0], description, source)
    after = (new_description, choose_topics(propose_topics(repo.root), current[1]))
    report(current, after)
    return after


def update_about(repo) -> None:
    """Review and update the About box of the GitHub repository behind ``origin``."""
    if not isinstance(repo, GitRepo) or not repo.has_remote():
        warning("This requires an origin remote. Create or connect a GitHub repository first.")
        return
    slug = github_slug(repo.remote())
    if not slug:
        warning("Invalid remote: origin is not a github.com repository.")
        return
    with spinner("Reading current About from GitHub"):
        before = fetch_about(repo, slug)
    description, topics = propose(repo, before)
    added = [t for t in topics if t not in before[1]]
    removed = [t for t in before[1] if t not in topics]
    args = []
    if description != before[0]:
        args += ["--description", description]
    if added:
        args += ["--add-topic", ",".join(added)]
    if removed:
        args += ["--remove-topic", ",".join(removed)]
    if not args:
        set_action_outcome("SUCCESS", "GitHub About already up to date")
        say("\n  Nothing to change.")
        return
    if not confirm(f"Apply these changes to {slug}?"):
        warning("Cancelled. Nothing was changed on GitHub.")
        return
    with spinner("Updating GitHub About"):
        _gh(repo, "repo", "edit", slug, *args)
    note("GitHub description", before[0], description)
    note("GitHub topics", before[1], topics)
    success(f"GitHub About updated for {slug}.")
