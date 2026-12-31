"""Render README screenshots from real CLI output on a throwaway demo project (POSIX only).

Run from the repository root: ``python tools/screenshots.py``. Nothing touches GitHub.
"""
import html
import os
import pty
import re
import select
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
COLS, CW, LH = 82, 8.4, 19
BG, FG = "#141414", "#F2F2F2"
NAMED = {90: "#6b7a78", 92: "#4ee59a", 95: "#d670d6", 96: "#4fd8ea", 97: "#ffffff", 37: "#b8c2c0"}
ANSI = re.compile(r"\x1b\[([0-9;]*)([A-Za-z])|\r|\n|.", re.S)


def color256(n):
    if n >= 232:
        v = 8 + (n - 232) * 10
        return f"#{v:02x}{v:02x}{v:02x}"
    n -= 16
    steps = (0, 95, 135, 175, 215, 255)
    return "#%02x%02x%02x" % (steps[n // 36], steps[n // 6 % 6], steps[n % 6])


def screen(data):
    """A tiny terminal: enough of ANSI for HIKARI's output. Returns rows of {column: cell}."""
    rows, row, col, fg, bold, dim = [{}], 0, 0, None, False, False
    for match in ANSI.finditer(data):
        token, args, code = match.group(), match.group(1), match.group(2)
        if code == "m":
            values = [int(v or 0) for v in args.split(";")]
            while values:
                v = values.pop(0)
                if v == 0:
                    fg, bold, dim = None, False, False
                elif v == 1:
                    bold = True
                elif v == 2:
                    dim = True
                elif v == 38 and len(values) >= 4 and values[0] == 2:
                    fg = "#%02x%02x%02x" % tuple(values[1:4])
                    del values[:4]
                elif v == 38 and len(values) >= 2:
                    values.pop(0)
                    fg = color256(values.pop(0))
                elif v in NAMED:
                    fg = NAMED[v]
        elif code == "J" and args in {"2", "3"}:
            rows, row, col = [{}], 0, 0
        elif code == "K":
            rows[row] = {}
        elif code == "G":
            col = int(args or 1) - 1
        elif code:
            continue
        elif token == "\r":
            col = 0
        elif token == "\n":
            row, col = row + 1, 0
            rows += [{}] * (row + 1 - len(rows))
            rows[row] = dict(rows[row])
        elif token.isprintable():
            if unicodedata.combining(token) or token == "\ufe0f":
                continue
            if col >= COLS:  # wrap like a real terminal
                row, col = row + 1, 0
                rows.insert(row, {})
            rows[row][col] = (token, fg or ("#858B82" if dim else FG), bold)
            col += 2 if unicodedata.east_asian_width(token) == "W" else 1
    while rows and not rows[-1]:
        rows.pop()
    return rows


def svg(rows, title):
    width, height = int(COLS * CW) + 32, len(rows) * LH + 58
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           'font-family="DejaVu Sans Mono, Menlo, Consolas, monospace" font-size="14">',
           f'<rect width="{width}" height="{height}" rx="10" fill="{BG}"/>']
    out += [f'<circle cx="{18 + i * 18}" cy="18" r="6" fill="{c}"/>' for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840"))]
    out.append(f'<text x="{width / 2}" y="23" fill="#7d8b89" text-anchor="middle">{html.escape(title)}</text>')
    for number, cells in enumerate(rows):
        y = 52 + number * LH
        for col, (char, fill, bold) in sorted(cells.items()):
            if char != " ":
                weight = ' font-weight="bold"' if bold else ""
                out.append(f'<text x="{16 + col * CW:.1f}" y="{y}" fill="{fill}"{weight}>{html.escape(char)}</text>')
    return "\n".join(out + ["</svg>"]) + "\n"


def session(argv, answers, cwd, env):
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe(sys.executable, [sys.executable, "-m", "hikari", *argv], env)
    data = b""

    def read():
        nonlocal data
        while select.select([fd], [], [], 1.5)[0]:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                return
            if not chunk:
                return
            data += chunk

    for answer in answers:
        read()
        os.write(fd, (answer + "\n").encode())
    read()
    os.waitpid(pid, 0)
    return data.decode("utf-8", "replace")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home, demo, bare = Path(tmp) / "home", Path(tmp) / "demo-app", Path(tmp) / "origin.git"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), HIKARI_HOME=str(home / ".hikari"), HIKARI_OFFLINE="1",
                   TERM="xterm-256color", COLORTERM="truecolor", COLUMNS=str(COLS), LINES="60", PYTHONPATH=str(ROOT / "src"))
        env.pop("NO_COLOR", None)

        def git(*args, cwd=demo):
            subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)

        git("init", "-q", "--bare", str(bare), cwd=tmp)
        git("init", "-q", "-b", "main", str(demo), cwd=tmp)
        git("config", "user.name", "Demo")
        git("config", "user.email", "demo@example.invalid")
        (demo / "app.py").write_text("print('hello')\n", encoding="utf-8")
        (demo / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-qm", "feat: first release")
        git("remote", "add", "origin", str(bare))
        git("push", "-qu", "origin", "main")
        (demo / "app.py").write_text("print('hello, world')\nprint('bye')\n", encoding="utf-8")
        (demo / "notes.md").write_text("# Notes\n", encoding="utf-8")

        shots = {
            "dashboard": (["."], ["0"], "hikari"),
            "status": (["status"], [], "hikari status"),
            "push": (["push"], ["1", "feat: friendlier greeting", "y"], "hikari push"),
            "misc": (["."], ["13", "q", "", "0"], "hikari → 13 MISC"),
        }
        OUT.mkdir(parents=True, exist_ok=True)
        for name, (argv, answers, title) in shots.items():
            raw = session(argv, answers, demo, env)
            if name == "dashboard":
                raw = raw[: raw.index("EXIT") + raw[raw.index("EXIT"):].index("\u276f")]
            if name == "misc":
                raw = raw[raw.index("\u250c\u2500 MISC"):]
                raw = raw[: raw.index("\u276f")]
            rows = screen(raw.replace(tmp, "~/demo"))
            (OUT / f"{name}.svg").write_text(svg(rows, title), encoding="utf-8")
            print(f"{name}.svg  {len(rows)} rows")


if __name__ == "__main__":
    main()
