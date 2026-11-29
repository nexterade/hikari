"""Opt-in local plugin loader. Only load plugins whose code you trust."""
from __future__ import annotations

import importlib.util
import logging
import os
from pathlib import Path

from .core.home import hikari_home

log = logging.getLogger(__name__)


class Plugin:
    name = "plugin"
    version = "0.0.0"
    description = ""

    def register(self, cli):
        raise NotImplementedError


def plugin_folder() -> Path:
    return hikari_home() / "plugins"


def plugins_disabled() -> bool:
    return os.environ.get("HIKARI_NO_PLUGINS") == "1"


def plugin_files(directory: str | Path | None = None) -> list[Path]:
    folder = Path(directory) if directory else plugin_folder()
    return sorted(folder.glob("*.py")) if folder.is_dir() else []


def load_plugins(cli, directory: str | Path | None = None) -> list[Plugin]:
    if plugins_disabled():
        return []
    loaded = []
    for file in plugin_files(directory):
        try:
            spec = importlib.util.spec_from_file_location(f"hikari_user_plugin_{file.stem}", file)
            if not spec or not spec.loader:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            plugin = getattr(module, "PLUGIN", None)
            if isinstance(plugin, Plugin):
                plugin.register(cli)
                loaded.append(plugin)
            else:
                log.warning("Plugin %s has no PLUGIN instance", file.name)
        except Exception as exc:  # a broken user plugin must never break HIKARI itself
            log.warning("Could not load plugin %s: %s", file.name, exc)
    return loaded
