"""
Says how newer versions of home-keeper reach this computer.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path

from keeper.agent import name_claude_settings
from keeper.copies.arrival import SKILL, find_by_hand
from keeper.copies.own_plugin import PLUGIN, find_in_claude, find_in_codex, read_plugin_file
from keeper.records import pick

IN_CLAUDE = (
    "Newer versions reach Claude Code by themselves, some minutes after a session starts. The next one has them."
)
NOT_IN_CLAUDE = (
    "Newer versions don't reach Claude Code by themselves yet. To switch that on: type /plugin, choose Marketplaces,"
    ' then {market}, then "Turn on auto-update", and start Claude Code again.'
)
STOPPED_IN_CLAUDE = (
    "Newer versions can't reach Claude Code by themselves, because {name} is set on this computer. By hand:"
    " claude plugin marketplace update {market} && claude plugin update {plugin}@{market}"
)
IN_CODEX = (
    "Newer versions reach Codex by themselves, when it starts for the first time after a restart of the computer."
)
BY_HAND = "The skills in {folder} get newer only by hand, with: npx skills update"
# What stops every plugin of Claude Code from getting newer by itself, and what lets them all the same.
STOPS = ("DISABLE_UPDATES", "DISABLE_AUTOUPDATER", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")
STILL_UPDATES = "FORCE_AUTOUPDATE_PLUGINS"
YES = ("1", "true", "yes", "on")


def explain_arrival(root: Path, environment: Mapping[str, str]) -> list[str]:
    """
    A line for each way in which the skills came here. Without any there is no line, and nothing newer can come.
    """
    said = [explain_in_claude(root, environment, market) for market in find_in_claude(root, environment)]
    said += [IN_CODEX] if any((skills / SKILL).is_file() for skills in find_in_codex(root, environment)) else []
    by_hand = {}
    for folder in find_by_hand(root, environment):
        with suppress(OSError):  # a folder that is closed
            if (folder / SKILL).is_file():  # npx skills keeps it once, with a link for each agent
                by_hand.setdefault((folder / SKILL).resolve(), BY_HAND.format(folder=folder))
    return [*said, *by_hand.values()]


def explain_in_claude(root: Path, environment: Mapping[str, str], market: str) -> str:
    def is_set(name: str) -> bool:
        return environment.get(name, "").lower() in YES

    if not is_updated(root, environment, market):
        return NOT_IN_CLAUDE.format(market=market)
    stop = next(filter(is_set, STOPS), "")
    if stop and not is_set(STILL_UPDATES):
        return STOPPED_IN_CLAUDE.format(name=stop, market=market, plugin=PLUGIN)
    return IN_CLAUDE


def is_updated(root: Path, environment: Mapping[str, str], market: str) -> bool:
    """
    Claude Code's settings go before what it wrote down itself when somebody chose it in the window.
    """
    for file in name_claude_settings(root, environment):
        with suppress(OSError, ValueError):  # not there, or it says nothing about this
            settings = json.loads(file.read_text(encoding="utf-8"))
            return pick(settings, bool, "extraKnownMarketplaces", market, "autoUpdate")
    with suppress(ValueError):
        return pick(read_plugin_file(environment, "known_marketplaces.json"), bool, market, "autoUpdate")
    return False
