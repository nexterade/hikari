"""Release preflight: files, version agreement, changelog head, layout. Exit 1 on any failure."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["README.md", "LICENSE", "CHANGELOG.md", "VERSION", "pyproject.toml", "docs/ARCHITECTURE.md",
            "src/hikari/__main__.py", "src/hikari/menus/__init__.py", "tests/test_structure.py"]
failures = []
for rel in REQUIRED:
    if not (ROOT / rel).is_file():
        failures.append(f"missing {rel}")
version = (ROOT / "VERSION").read_text().strip()
pep440 = version.replace("-dev", ".dev0")
if f'version = "{pep440}"' not in (ROOT / "pyproject.toml").read_text():
    failures.append(f"pyproject version != VERSION ({version})")
head = re.search(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M)
if not head or head.group(1) != version:
    failures.append("CHANGELOG top entry != VERSION")
if "12 menu" not in (ROOT / "README.md").read_text():
    failures.append("README must mention the 12 menus")
if any(p for p in ROOT.rglob("*.bak")):
    failures.append("stray .bak files")
print("PREFLIGHT " + ("FAIL: " + "; ".join(failures) if failures else "PASS"))
sys.exit(1 if failures else 0)
