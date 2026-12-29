"""
What kind of file a path is.
"""

from __future__ import annotations

import posixpath
import re
from typing import Any

from keeper.paths import is_note
from keeper.settings import HOME, is_ignored

SETTINGS = (".json", ".jsonc", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".properties")
MADE_BY_A_TOOL = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|pnpm-lock\.yaml|[^/]+\.lock)$")


def is_swept(path: str, config: dict[str, Any]) -> bool:
    return not (is_ignored(path, config) or path.startswith(f"{HOME}/") or MADE_BY_A_TOOL.search(path) or "\n" in path)


def can_be_added_to(path: str) -> bool:
    """
    Notes and settings. An edit to code that exists already isn't read, unless the person called the file fine and it
    changed a lot since.
    """
    return is_note(path) or path.lower().endswith(SETTINGS) or posixpath.basename(path).startswith(".env")
