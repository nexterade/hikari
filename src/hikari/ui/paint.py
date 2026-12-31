"""One painter for every menu: green labels and keys, blue numbers, bright values, dim notes.

``say`` and ``ask`` replace ``print`` and ``input`` in the menus. Without a color terminal they
are pass-through, and text that already carries colors is never repainted.
"""
from __future__ import annotations

import re

from .term import color, color_enabled
from .theme import BOLD, BORDER, MUTED, ACCENT, ACCENT_BOLD, BLUE, DANGER, KEY, WARN, TEXT

BRIGHT = BOLD + TEXT
GOOD = {"clean", "yes", "present", "enabled", "in sync"}
BAD = {"dirty", "no", "absent", "missing", "(not configured)", "(none)", "(not detected)"}

_TOKENS = re.compile(
    r"(?P<yesno>\[[yY]/[nN]\])"
    r"|(?P<note>(?<!\w)\([^()]*\))"
    r"|(?P<version>(?<![\w.])v\d+\.\d+\.\d+\b)"
    r"|(?P<plus>(?<![\w+])\+\d+\b)"
    r"|(?P<minus>(?<![\w-])-\d+\b)"
    r"|(?P<hash>\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b)"
    r"|(?P<number>(?<![\w.:/#-])\d+(?![\w.:/-]))")
_MARKER = re.compile(r"\[(\d{1,3}|[A-Za-z])\]")
_HEADING = re.compile(r"^\s*[A-Z][A-Z0-9 &/.'→()—-]{3,}$")
_FIELD = re.compile(r"^(\s+)([A-Za-z.][\w ./-]{0,21}?)(\s{2,}:?\s*|\s*:\s+)(\S.*)$")
_COLON = re.compile(r"^(\s*)([A-Za-z][\w /-]{1,30})(:\s+)(\S.*)$")
_MARK = re.compile(r"^(\s*)([✓✗⚠•·→+−!●⊘◆])(\s+)(.*)$")


def _inline(text: str, base: str = "") -> str:
    """Highlight tokens inside a sentence; everything else keeps ``base``."""
    def plain(part: str) -> str:
        return color(part, base) if part and base else part

    out, last = [], 0
    for match in _TOKENS.finditer(text):
        out.append(plain(text[last:match.start()]))
        kind, value = match.lastgroup, match.group()
        if kind == "yesno":
            out.append(color("[", BORDER) + color(value[1], ACCENT_BOLD) + color("/", BORDER)
                       + color(value[3], WARN) + color("]", BORDER))
        else:
            code = {"note": MUTED, "version": KEY, "plus": ACCENT_BOLD, "minus": DANGER,
                    "hash": BLUE, "number": BLUE}[kind]
            out.append(color(value, code))
        last = match.end()
    out.append(plain(text[last:]))
    return "".join(out)


def _value(text: str) -> str:
    first = text.split(" — ")[0].split(" (")[0].strip().lower() or text.lower()
    if first in GOOD:
        return color(text, ACCENT_BOLD)
    if first in BAD:
        return color(text, WARN)
    return _inline(text, TEXT)


def _options(line: str) -> str:
    """``[1] Summary   [2] Logs`` with green keys and bright labels."""
    parts = _MARKER.split(line)
    out = [parts[0]]
    for key, label in zip(parts[1::2], parts[2::2]):
        out.append(color("[", BORDER) + color(key, KEY) + color("]", BORDER) + _inline(label, BRIGHT))
    return "".join(out)


def _line(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return line
    if set(stripped) <= set("=-─"):
        return color(line, BORDER)
    if _HEADING.match(line):
        return color(line, ACCENT_BOLD)
    if re.match(r"^\s*\[(\d{1,3}|[A-Za-z])\]\s", line):
        return _options(line)
    if match := _MARK.match(line):
        indent, mark, gap, rest = match.groups()
        return indent + color(mark, DANGER if mark in "✗−" else WARN if mark in "⚠!" else ACCENT_BOLD) + gap + _inline(rest)
    if match := (_FIELD.match(line) or _COLON.match(line)):
        indent, label, gap, value = match.groups()
        return indent + color(label, ACCENT) + color(gap, BORDER) + _value(value)
    return _inline(line)


def paint(text: str) -> str:
    if not color_enabled() or "\x1b" in text:
        return text
    return "\n".join(_line(line) for line in text.split("\n"))


def say(*values, sep: str = " ", end: str = "\n", flush: bool = False) -> None:
    print(paint(sep.join(str(value) for value in values)), end=end, flush=flush)


def ask(prompt: str = "") -> str:
    return input(paint(prompt))
