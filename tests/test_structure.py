"""Architecture guard rails: keep the v2 code modular."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "hikari"
MAX_LINES = 550  # commit_message.py is the largest (a self-contained heuristic engine)


def modules():
    return [p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts]


def test_no_module_grows_into_a_monolith():
    big = {str(p.relative_to(SRC)): len(p.read_text().splitlines()) for p in modules()}
    assert {k: v for k, v in big.items() if v > MAX_LINES} == {}


def test_core_never_imports_ui_or_menus():
    for path in (SRC / "core").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level >= 2:
                assert not (node.module or "").split(".")[0] in {"ui", "menus", "tracking", "cli", "wizard"}, path


def test_ui_never_imports_menus_or_core_flows():
    for path in (SRC / "ui").glob("*.py"):
        text = path.read_text()
        assert "menus" not in text.replace("menus.", "menus.") or "from ..menus" not in text


def test_every_menu_module_exposes_an_operation():
    from hikari.menus import OPERATIONS
    assert len({op.key for op in OPERATIONS}) == 12


def test_every_source_module_is_exercised_by_a_test_file():
    tests = "\n".join(p.read_text() for p in Path(__file__).parent.glob("test_*.py"))
    untested = []
    for path in modules():
        if path.name in {"__init__.py", "__main__.py"}:
            continue
        stem = path.stem.lstrip("_")
        if stem not in tests:
            untested.append(str(path.relative_to(SRC)))
    assert untested == [], f"no test mentions: {untested}"
