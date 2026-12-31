"""The HIKARI identity banner (same layout as hikari-clash) with an optional info block."""
from __future__ import annotations

import textwrap

from .term import color, terminal_width
from .theme import BORDER, MUTED, ACCENT, ACCENT_BOLD, BRAND, TEXT


def banner(version: str, info=None) -> None:
    """Print the 2-line title + rule, then an optional ``label : value`` block.

    ``info`` is a list of ``(label, value[, color])`` rows shown under the first rule and
    closed by another rule.
    """
    width = terminal_width()
    sep = "─" * min(max(width - 2, 24), 76)
    ver = version.lstrip("v")
    print()
    print(
        color("▸_ ", ACCENT)
        + color("H I K A R I", BRAND)
        + color(" ./GIT", ACCENT)
        + color(" // ", BORDER)
        + color("LOCAL WORKSPACE", ACCENT_BOLD)
    )
    lead, tail = f"v{ver} · OFFLINE-FIRST · ", "LOCAL + OPTIONAL GIT"
    if len(lead) + len(tail) <= width - 1:
        print(color(lead, MUTED) + color(tail, ACCENT))
    else:
        print(color((lead + tail)[: max(12, width - 2)], MUTED))
    print(color(sep, BORDER))
    if info:
        label_w = max(len(r[0]) for r in info) + 1
        prefix_len = 2 + label_w + 2
        avail = max(8, width - prefix_len - 1)
        for row in info:
            label, value = row[0], str(row[1])
            vc = row[2] if len(row) > 2 and row[2] else TEXT
            chunks = textwrap.wrap(value, width=avail, break_long_words=True, break_on_hyphens=False) or [""]
            print(f"  {color(label.ljust(label_w), MUTED)}{color(': ', BORDER)}{color(chunks[0], vc)}")
            for chunk in chunks[1:]:
                print(" " * prefix_len + color(chunk, vc))
        print(color(sep, BORDER))
