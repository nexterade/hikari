"""[2] GHOST GREP: smart project-wide pattern search."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from ...ui.paint import ask, say
from ...core.home import hikari_home
from ...core.secrets import has_secret_content, is_secret_name
from ...tracking import error, success, warning
from ...ui import color, spinner
from ...ui.term import panel_width, rule
from ...ui.theme import BOLD, DIM, GRAY_BORDER, OCEAN_BLUE, VALUE_WHITE
from ._util import header, walk_files

_SNIPPET = 160
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_HIDDEN = "(hidden: secret-like file)"


def _clean(line: str) -> str:
    """No tabs or control codes, so file content cannot drive the terminal."""
    return _CONTROL.sub(" ", line.rstrip("\r\n").replace("\t", "    "))


def _snippet(line: str, rx: re.Pattern) -> str:
    """At most ``_SNIPPET`` characters, always including the first match."""
    match = rx.search(line)
    start = max(0, match.start() - _SNIPPET // 3) if match and len(line) > _SNIPPET else 0
    end = start + _SNIPPET
    return ("…" if start else "") + line[start:end] + ("…" if end < len(line) else "")


def _highlight(text: str, rx: re.Pattern) -> str:
    """Dim context, bright matches."""
    parts, last = [], 0
    for match in rx.finditer(text):
        if match.end() == match.start():
            continue
        parts.append(color(text[last:match.start()], DIM))
        parts.append(color(match.group(), BOLD + VALUE_WHITE))
        last = match.end()
    parts.append(color(text[last:], DIM))
    return "".join(parts)


def search(root: Path, rx: re.Pattern, limit: int) -> tuple[list[dict], bool]:
    """Matches grouped per file, and whether the result limit cut the search short."""
    root = Path(root).resolve()
    files, found = [], 0
    for path in sorted(walk_files(root)):
        hits = []
        try:
            with path.open("r", encoding="utf-8") as handle:
                for number, line in enumerate(handle, 1):
                    line = _clean(line)
                    if rx.search(line):
                        hits.append({"line": number, "text": _snippet(line, rx)})
                        found += 1
                        if found >= limit:
                            break
        except (OSError, UnicodeDecodeError):
            continue
        if hits:
            relative = path.relative_to(root).as_posix()
            secret = is_secret_name(relative) or has_secret_content(path)
            files.append({"path": relative, "secret": secret, "matches": hits})
        if found >= limit:
            return files, True
    return files, False


def _print_results(files: list[dict], rx: re.Pattern) -> None:
    separator = color("  " + rule(panel_width() - 2), GRAY_BORDER)
    for item in files:
        say(separator)
        say(f"  📄 {color(item['path'], OCEAN_BLUE)}  {color(str(len(item['matches'])) + ' match(es)', DIM)}")
        width = len(str(item["matches"][-1]["line"]))
        for hit in item["matches"]:
            say(f"     {color(str(hit['line']).rjust(width) + ' │', GRAY_BORDER)} {_highlight(hit['text'], rx)}")
    say(separator)
    say(f"\n  {color('FILES FOUND', BOLD + VALUE_WHITE)} ({len(files)})")
    for item in files:
        say(f"  📄 {color(item['path'], OCEAN_BLUE)}  {color('×' + str(len(item['matches'])), DIM)}")


def _fenced(lines: list[str]) -> list[str]:
    longest = max((len(run) for line in lines for run in re.findall(r"`+", line)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence + "text", *lines, fence]


def write_reports(folder: Path, root: Path, pattern: str, regex: bool, files: list[dict],
                  truncated: bool) -> tuple[Path, Path]:
    """Save the results as JSON and Markdown; lines from secret-like files are masked."""
    now = datetime.now().astimezone()
    safe = [{"path": item["path"], "count": len(item["matches"]),
             "matches": [{"line": hit["line"], "text": _HIDDEN if item["secret"] else hit["text"]}
                         for hit in item["matches"]]} for item in files]
    data = {"tool": "HIKARI Ghost Grep", "created": now.isoformat(timespec="seconds"), "root": str(root),
            "pattern": pattern, "regex": regex, "files_found": len(safe),
            "total_matches": sum(item["count"] for item in safe), "truncated": truncated, "files": safe}
    out = ["# Ghost Grep Report", "", f"- Project: `{root}`", f"- Pattern: `{pattern}`" + (" (regex)" if regex else ""),
           f"- Created: {data['created']}", f"- Files: {data['files_found']}", f"- Matches: {data['total_matches']}"
           + (" (result limit reached)" if truncated else ""), "", "## Files found", ""]
    out += [f"- `{item['path']}` ({item['count']})" for item in safe]
    for item in safe:
        out += ["", "---", "", f"## `{item['path']}`", ""]
        out += _fenced([f"{hit['line']}: {hit['text']}" for hit in item["matches"]])

    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w.-]+", "-", Path(root).name) or "project"
    stem = f"grep-{name}-{now:%Y%m%d-%H%M%S}"
    number = 1
    while (folder / f"{stem}.json").exists() or (folder / f"{stem}.md").exists():
        number += 1
        stem = f"grep-{name}-{now:%Y%m%d-%H%M%S}-{number}"
    json_path, md_path = folder / f"{stem}.json", folder / f"{stem}.md"
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return json_path, md_path


def ghost_grep(root: Path) -> None:
    header("Ghost Grep", "Smart project-wide pattern search")
    pattern = ask("  Pattern: ").strip()
    if not pattern:
        warning("Empty pattern.")
        return
    regex = ask("  Regex mode? [y/N]: ").strip().lower() in {"y", "yes"}
    try:
        rx = re.compile(pattern if regex else re.escape(pattern), re.I)
    except re.error as exc:
        error(f"Invalid regex: {exc}")
        return
    limit_raw = ask("  Max results [300]: ").strip()
    try:
        limit = max(1, int(limit_raw or "300"))
    except ValueError:
        limit = 300
    with spinner("Searching project files"):
        files, truncated = search(root, rx, limit)
    total = sum(len(item["matches"]) for item in files)
    if not files:
        success("Found 0 match(es).")
        return
    _print_results(files, rx)
    say()
    success(f"Found {total} match(es) in {len(files)} file(s)." + (" Result limit reached." if truncated else ""))

    default = hikari_home() / "reports" / "grep"
    say(color(f"  Default report folder: {default}", DIM))
    answer = ask("  Save .json + .md [ENTER = default, - = skip, or type a folder]: ").strip()
    if answer == "-":
        return
    folder = Path(answer).expanduser() if answer else default
    if not folder.is_absolute():
        folder = Path(root) / folder
    json_path, md_path = write_reports(folder, Path(root).resolve(), pattern, regex, files, truncated)
    say(f"  📄 {color(str(json_path), OCEAN_BLUE)}")
    say(f"  📄 {color(str(md_path), OCEAN_BLUE)}")
