"""The 13 dashboard menus. Each module exposes ``OPERATION`` (see :class:`base.Operation`)."""
from __future__ import annotations

from . import actions, gitignore, guide, manage, misc, pull, push, release, repository, scan, status, sync, troubleshoot
from .base import Operation

OPERATIONS: tuple[Operation, ...] = tuple(
    module.OPERATION
    for module in (status, scan, pull, push, sync, release, repository, gitignore, manage, guide, troubleshoot, misc, actions)
)
BY_KEY = {op.key: op for op in OPERATIONS}

__all__ = ["BY_KEY", "OPERATIONS", "Operation"]
