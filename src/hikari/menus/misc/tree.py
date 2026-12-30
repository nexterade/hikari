"""[1] TREE PRINTER: project tree plus a Python dependency / orphan audit."""
from __future__ import annotations

import ast
from pathlib import Path

from ...ui.paint import say
from ...ui import color, spinner
from ...ui.theme import BOLD, DIM, OCEAN_BLUE
from ._util import header, walk_files


STDLIB = set("os sys json re time datetime math random hashlib itertools functools collections pathlib shutil glob subprocess argparse logging unittest typing dataclasses enum io textwrap string ast importlib traceback socket http urllib base64 binascii csv sqlite3 pickle copy pprint uuid secrets hmac tempfile contextlib warnings platform getopt configparser webbrowser zipfile tarfile gzip struct array queue threading multiprocessing asyncio concurrent signal".split())


def tree_printer(root: Path) -> None:
    header("Tree Printer", "Project tree + Python dependency/orphan audit")
    with spinner("Reading project tree"):
        pyfiles = list(p for p in walk_files(root) if p.suffix == ".py")
        all_paths = sorted(p.relative_to(root).as_posix() for p in walk_files(root))
    for rel in all_paths[:500]:
        depth = rel.count("/")
        name = Path(rel).name
        icon = "📁" if "." not in name else "📄"
        say("  " + "  " * depth + icon + " " + name)
    if len(all_paths) > 500:
        say(color(f"  … {len(all_paths)-500} more files omitted", DIM))

    imported: set[str] = set()
    for p in pyfiles:
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except (OSError, UnicodeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for mod in names:
                top = mod.split(".")[0]
                if top in STDLIB:
                    continue
                candidate = root / (mod.replace(".", "/") + ".py")
                package = root / mod.replace(".", "/") / "__init__.py"
                if candidate.is_file():
                    imported.add(candidate.relative_to(root).as_posix())
                elif package.is_file():
                    imported.add(package.relative_to(root).as_posix())
    orphans = [p.relative_to(root).as_posix() for p in pyfiles if p.name != "__init__.py" and p.relative_to(root).as_posix() not in imported]
    say("\n" + color("Dependency audit", BOLD + OCEAN_BLUE))
    say(f"  Python files : {len(pyfiles)}")
    say(f"  Imported     : {len(imported)}")
    say(f"  Possible orphan files: {len(orphans)}")
    for rel in orphans[:80]:
        say(color(f"    • {rel}", OCEAN_BLUE))
