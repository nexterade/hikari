"""Version discipline: VERSION, pyproject, changelog head and the runtime all agree."""
import re
from pathlib import Path

from hikari import __version__, get_version

ROOT = Path(__file__).resolve().parents[1]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def test_version_file_is_plain_semver():
    version = (ROOT / "VERSION").read_text().strip()
    assert SEMVER.match(version), "release versions are X.Y.Z (no -dev suffix)"


def test_versions_agree():
    version = (ROOT / "VERSION").read_text().strip()
    assert f'version = "{version}"' in (ROOT / "pyproject.toml").read_text()
    head = re.search(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M).group(1)
    assert head == version
    assert get_version().lstrip("v") == version == __version__.lstrip("v")


def test_changelog_has_no_duplicate_versions_and_descends():
    heads = re.findall(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M)
    assert len(heads) == len(set(heads))
    key = lambda v: tuple(int(p) for p in v.split("."))
    assert heads == sorted(heads, key=key, reverse=True)
