"""
Finds home-keeper among the skills on this computer, and knows how newer versions get there.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import IN_A_PLUGIN, find_settings_folders
from keeper.records import pick
from keeper.settings import STARTER
from keeper.version import read_version

SKILL = f"home-repair/{STARTER.name}"  # in every folder with skills
PLUGIN = "home-keeper"
IN_A_PROJECT = (".agents/skills", ".claude/skills")
IN_CLAUDE = (
    "Newer versions reach Claude Code by themselves, some minutes after a session starts. The next one has them."
)
NOT_IN_CLAUDE = (
    "Newer versions don't reach Claude Code by themselves yet. To switch that on: type /plugin, choose Marketplaces,"
    ' then {market}, then "Turn on auto-update", and start Claude Code again.'
)
IN_CODEX = (
    "Newer versions reach Codex by themselves, when it starts for the first time after a restart of the computer."
)
BY_HAND = "The skills in {folder} get newer only by hand, with: npx skills update"


class Arrived(NamedTuple):
    version: int
    start_file: Path


def find_arrived(root: Path, environment: Mapping[str, str]) -> list[Arrived]:
    """
    One of each version, the highest first.
    """
    claude, codex = find_settings_folders(environment)
    places = [*find_folders(root, environment), *codex.glob(IN_A_PLUGIN)]
    places += [folder / "skills" for folders in find_in_claude(claude, environment).values() for folder in folders]
    found: dict[int, Arrived] = {}
    for place in places:
        with suppress(OSError):  # a folder that is closed
            version = read_version(place / SKILL)
            if version is not None:
                found.setdefault(version, Arrived(version, place / SKILL))
    return sorted(found.values(), reverse=True)


def explain_arrival(root: Path, environment: Mapping[str, str]) -> list[str]:
    """
    A line for each way in which the skills came here. Without any there is no line, and nothing newer can come.
    """
    claude, codex = find_settings_folders(environment)
    markets = find_in_claude(claude, environment)
    known = read_plugin_file(claude, environment, "known_marketplaces.json") if markets else {}
    said = [IN_CLAUDE if is_updated(known, market) else NOT_IN_CLAUDE.format(market=market) for market in markets]
    said += [IN_CODEX] if any(codex.glob(f"{IN_A_PLUGIN}/{SKILL}")) else []
    by_hand = {}
    for folder in find_folders(root, environment):
        with suppress(OSError):
            if (folder / SKILL).is_file():  # npx skills keeps it once, with a link for each agent
                by_hand.setdefault((folder / SKILL).resolve(), BY_HAND.format(folder=folder))
    return [*said, *by_hand.values()]


def find_folders(root: Path, environment: Mapping[str, str]) -> list[Path]:
    """
    Where skills are that no plugin brought.
    """
    claude, codex = find_settings_folders(environment)
    own = [claude / "skills", Path.home() / ".agents/skills", codex / "skills"]
    return [*(root / folder for folder in IN_A_PROJECT), *own]


def find_in_claude(claude: Path, environment: Mapping[str, str]) -> dict[str, list[Path]]:
    """
    For each marketplace that home-keeper came from, where Claude Code's own list says that it is. Folders of versions
    that are over stay there too, also of one that was withdrawn, so looking for them isn't enough.
    """
    with suppress(ValueError):  # in another shape
        installed = pick(read_plugin_file(claude, environment, "installed_plugins.json"), dict, "plugins")
        return {
            name.partition("@")[2]: [Path(pick(one, str, "installPath")) for one in pick(those, list)]
            for name, those in installed.items()
            if name.partition("@")[0] == PLUGIN
        }
    return {}


def read_plugin_file(claude: Path, environment: Mapping[str, str], name: str) -> dict[str, Any]:
    folder = Path(environment.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or claude / "plugins")
    with suppress(OSError, ValueError):  # not there, or damaged
        return pick(json.loads((folder / name).read_text(encoding="utf-8")), dict)
    return {}


def is_updated(known: dict[str, Any], market: str) -> bool:
    with suppress(ValueError):
        return pick(known, bool, market, "autoUpdate")
    return False
