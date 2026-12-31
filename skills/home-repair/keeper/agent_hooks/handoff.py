"""
Says whether the handoff has the hooks that it needs.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import TOOLS
from keeper.agent_hooks.old_handoff import explain_old_hook, find_old_hooks, name_tool_at_work
from keeper.agent_hooks.quiet_script import explain_quiet
from keeper.agent_hooks.read import STARTS, Hook, find_hooks, fits_each
from keeper.agent_hooks.write import HOOK_FILES, NEEDS, SWITCHES, TRUST_IN_CODEX, name_need
from keeper.handoffs.old import explain_clearing_up
from keeper.settings import CONFIG, OWN_COMMAND, is_in_use, load_config_or_defaults
from keeper.wording import show


def show_hooks(root: Path, environment: Mapping[str, str]) -> int:
    """
    Whether the switches have the hooks that they need, and what each other hook about a handoff does. home-setup runs
    it, so that no model has to open a settings file or a script. What a company set isn't seen.
    """
    config = load_config_or_defaults(root)
    tool = name_tool_at_work(environment)
    hooks, _ = find_hooks(root, tool, environment)
    needs, is_well = explain_needs(hooks, config, tool)
    wrong = [
        f"Runs a command that home-keeper doesn't have for hooks: {name_hook(hook)}. It does nothing, and can stop"
        f" every message of the person. {OWN_COMMAND} hooks {tool} --write puts the right one in"
        f" {HOOK_FILES[tool]}."
        for hook in hooks
        if hook.is_ours() and not hook.is_right()
    ]
    others, closed = find_old_hooks(root, tool, environment)
    said = [f"{explain_old_hook(one)} {explain_quiet(one, environment)}".rstrip() for one in others]
    lines = [*said, *(f"Couldn't look in {file}." for file in closed)]
    others_say = lines or ["No other hook seems to be about a handoff."]
    show(f"the hooks of {TOOLS[tool]} here", [*needs, *wrong, *others_say, explain_clearing_up(config)])
    return 0 if is_well and not wrong else 1


def explain_needs(hooks: list[Hook], config: dict[str, Any], tool: str) -> tuple[list[str], bool]:
    """
    A line for each switch, and whether all that is switched on works.
    """
    switched_on = [switch for switch in SWITCHES if config["handoff"][switch]]
    if not switched_on:
        return ["The automatic handoff, the pick-up and the reminder are switched off, so none does anything."], True
    if not is_in_use(config):
        return [f'home-keeper itself is switched off, with "mode" in {CONFIG}, so nothing of the handoff works.'], False
    there = {
        name_need(hook.event, hook.text)
        for hook in hooks
        if hook.is_ours() and hook.is_right() and (hook.event != "SessionStart" or is_for_each_start(hook))
    }
    lines, is_well = [], True
    is_saving = "save_by_itself" in switched_on
    for switch in ["save_by_itself"] if is_saving else SWITCHES:
        name, _ = SWITCHES[switch]
        missing = [event for event in NEEDS[f"handoff.{switch}"] if event not in there]
        if switch not in switched_on:
            lines.append(f"The {name} is switched off.")
        elif missing:
            is_well = False
            lines.append(f"The {name} is switched on, but doesn't work yet. Missing here: {', '.join(missing)}.")
        else:
            lines.append(f"The {name} is switched on, and its hooks are there.")
    if is_well and is_saving:
        lines.append("It does what the pick-up and the reminder do, so it doesn't matter whether those are on.")
    if is_well and tool == "codex":
        lines.append(TRUST_IN_CODEX)
    return lines, is_well


def is_for_each_start(hook: Hook) -> bool:
    return fits_each(hook.matcher, STARTS)


def name_hook(hook: Hook) -> str:
    return f"{hook.file}, on {hook.event}"
