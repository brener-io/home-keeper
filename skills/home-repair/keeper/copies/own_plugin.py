"""
Knows where home-keeper is as a plugin of Claude Code or Codex, for the project that a session works in.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.agent import IN_A_PLUGIN, find_settings_folders, name_claude_settings
from keeper.agent_hooks.read import read_hook_file
from keeper.git import find_main_folder
from keeper.records import pick

PLUGIN = "home-keeper"
IN_CODEX_LOCAL = "local"  # Codex takes this one before any number


def find_in_claude(root: Path, environment: Mapping[str, str]) -> dict[str, list[Path]]:
    """
    For each marketplace that it came from, the folders with skills. Claude Code's own list says where they are: folders
    of versions that are over stay on the disk too, also of one that was withdrawn, so looking for them isn't enough.
    """
    try:
        installed = pick(read_plugin_file(environment, "installed_plugins.json"), dict, "plugins")
        found = {
            name: [Path(pick(one, str, "installPath")) / "skills" for one in pick(those, list) if is_for(root, one)]
            for name, those in installed.items()
            if name.partition("@")[0] == PLUGIN
        }
    except ValueError:  # in another shape
        return {}
    off = find_switched_off(name_claude_settings(root, environment)) if found else set()
    return {name.partition("@")[2]: folders for name, folders in found.items() if folders and name not in off}


def is_for(root: Path, installed: dict[str, Any]) -> bool:
    """
    Whether it was installed for every project, or for this one.
    """
    project = pick(installed, dict).get("projectPath")
    if not isinstance(project, str):
        return True
    place = Path(project).resolve()
    return any(own in (place, *place.parents) for own in (root.resolve(), find_main_folder(root).resolve()))


def find_in_codex(root: Path, environment: Mapping[str, str]) -> list[Path]:
    """
    Its folders with skills, one for each marketplace: the version that Codex itself takes when there are more.
    """
    _, codex = find_settings_folders(environment)
    places: dict[str, list[Path]] = {}
    for skills in codex.glob(IN_A_PLUGIN):
        places.setdefault(skills.parents[2].name, []).append(skills)
    off = find_switched_off([root / ".codex/config.toml", codex / "config.toml"]) if places else set()
    return [max(those, key=rank_in_codex) for market, those in places.items() if f"{PLUGIN}@{market}" not in off]


def rank_in_codex(skills: Path) -> tuple[bool, list[int], str]:
    name = skills.parent.name
    return name == IN_CODEX_LOCAL, [int(number) for number in re.findall(r"\d+", name.partition("-")[0])], name


def find_switched_off(files: Iterable[Path]) -> set[str]:
    """
    The plugins that these settings switch off. The first file that names a plugin decides about it.
    """
    plugins: dict[str, Any] = {}
    for file in files:
        with suppress(OSError, ValueError):  # not there, or for its own tool to complain about
            plugins = {**read_hook_file(file).plugins, **plugins}
    return {name for name, is_on in plugins.items() if is_on is False}


def read_plugin_file(environment: Mapping[str, str], name: str) -> dict[str, Any]:
    """
    One of Claude Code's own lists. Empty when it isn't there or is damaged.
    """
    claude, _ = find_settings_folders(environment)
    folder = Path(environment.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or claude / "plugins")
    with suppress(OSError, ValueError):
        return pick(json.loads((folder / name).read_text(encoding="utf-8")), dict)
    return {}
