"""
Says how newer versions of home-keeper reach this computer.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.agent import find_settings_folders, name_claude_settings
from keeper.copies.arrival import SKILL, find_by_hand
from keeper.copies.own_plugin import PLUGIN, find_in_claude, find_in_codex, read_plugin_file
from keeper.records import pick

IN_CLAUDE = (
    "Newer versions reach Claude Code by themselves, some minutes after a session starts. The next one has them."
)
SWITCH_ON = 'type /plugin, choose Marketplaces, then {market}, then "Turn on auto-update", and start Claude Code again.'
NOT_IN_CLAUDE = f"Newer versions don't reach Claude Code by themselves yet. To switch that on: {SWITCH_ON}"
STOPPED_IN_CLAUDE = (
    "Newer versions can't reach Claude Code by themselves, because {name} is set on this computer. By hand:"
    " claude plugin marketplace update {market} && claude plugin update {plugin}@{market}"
)
OFF_IN_CLAUDE = (
    "Newer versions can't reach Claude Code by themselves, because its own updates are turned off. To turn them on:"
    ' type /config, choose Auto-update channel, then "Enable with latest channel", and start Claude Code again. Or let'
    ' only plugins get newer, and Claude Code stay as it is: put "FORCE_AUTOUPDATE_PLUGINS": "1" under "env" in'
    " {settings}, and start it again."
)
UNKNOWN_IN_CLAUDE = (
    "home-keeper can't find out whether Claude Code's own updates are on, because it can't read {file}. When they are"
    " off, nothing newer arrives by itself. To see it: type `claude doctor` in a terminal, and look for"
    ' "Auto-updates".'
)
THEN_SWITCH_ON = f" After that, this has to be switched on too: {SWITCH_ON}"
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
    variables = read_variables(root, environment)

    def is_set(name: str) -> bool:
        return str(variables.get(name, "")).lower() in YES

    is_on = is_updated(root, environment, market)
    is_forced = is_set(STILL_UPDATES)
    stop = next(filter(is_set, STOPS), "")
    if is_on and stop and not is_forced:
        return STOPPED_IN_CLAUDE.format(name=stop, market=market, plugin=PLUGIN)
    if not stop and not is_forced and (said := explain_own_updates(root, environment)):
        return said if is_on else said + THEN_SWITCH_ON.format(market=market)
    return IN_CLAUDE if is_on else NOT_IN_CLAUDE.format(market=market)


def read_variables(root: Path, environment: Mapping[str, str]) -> dict[str, Any]:
    """
    The environment as Claude Code has it: what its settings say about a variable goes before the terminal.
    """
    variables: dict[str, Any] = dict(environment)
    for file in reversed(name_claude_settings(root, environment)):
        with suppress(OSError, ValueError):  # not there, or it sets none
            variables.update(pick(json.loads(file.read_text(encoding="utf-8")), dict, "env"))
    return variables


def explain_own_updates(root: Path, environment: Mapping[str, str]) -> str:
    """
    What to say when Claude Code's own updates are off, because then no plugin gets newer. Empty when they are on.

    This reads the file that Claude Code writes for itself. `claude doctor` knows it for sure, but takes seven seconds.
    The manual names the file and not this setting, so what counts here was tried with version 2.1.358: only a plain
    false, and not when Claude Code came from its own installer and marked that false as one to ignore.
    """
    file = find_own_file(environment)
    try:
        stored = pick(json.loads(file.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):  # Claude Code always writes it, so without it nobody knows
        return UNKNOWN_IN_CLAUDE.format(file=file)
    is_ignored = stored.get("installMethod") == "native" and stored.get("autoUpdatesProtectedForNative") is True
    if stored.get("autoUpdates") is not False or is_ignored:
        return ""
    return OFF_IN_CLAUDE.format(settings=name_claude_settings(root, environment)[-1])


def find_own_file(environment: Mapping[str, str]) -> Path:
    """
    An older name goes first, if something is in that file. The manual doesn't say so, but version 2.1.358 does,
    where it tells people which of the two holds their own MCP servers.
    """
    folder, _ = find_settings_folders(environment)
    older = folder / ".config.json"
    with suppress(OSError):  # not there
        if older.stat().st_size:
            return older
    return Path(environment.get("CLAUDE_CONFIG_DIR") or Path.home()) / ".claude.json"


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
