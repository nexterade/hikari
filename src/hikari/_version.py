"""Resolve HIKARI version without allowing stale installed metadata to override a checkout."""
from importlib.metadata import PackageNotFoundError, version as metadata_version
from pathlib import Path
import pkgutil
import re


def _valid_version(value: str) -> bool:
    return bool(re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", value.strip()))


def get_version() -> str:
    # A source checkout is authoritative. This prevents an older globally installed
    # hikari-git distribution from making a newer checkout display the old version.
    version_file = Path(__file__).resolve().parents[2] / "VERSION"
    try:
        source_version = version_file.read_text(encoding="utf-8").strip()
        if _valid_version(source_version):
            return source_version
    except OSError:
        pass

    # Inside the Android app the package is imported straight from the APK, which carries its own copy.
    try:
        bundled = pkgutil.get_data(__package__, "BUILD_VERSION") if __package__ else None
        if bundled and _valid_version(bundled.decode("utf-8")):
            return bundled.decode("utf-8").strip()
    except (OSError, ValueError):
        pass

    # Installed-wheel fallback: VERSION may not be present outside a source checkout.
    try:
        installed_version = metadata_version("hikari-git").strip()
        if _valid_version(installed_version):
            return installed_version
    except PackageNotFoundError:
        pass
    return "0+unknown"
