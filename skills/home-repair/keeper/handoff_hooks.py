"""
Whether the handoff has the hooks that it needs, and which others are about one.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import TOOLS, find_own_tool
from keeper.errors import SetupError
from keeper.old_handoffs import explain_clearing_up
from keeper.paths import straighten
from keeper.read_hooks import STARTS, Hook, find_hooks, fits_each
from keeper.settings import CONFIG, OWN_COMMAND, is_in_use, load_config_or_defaults
from keeper.wording import show
from keeper.write_hooks import HOOK_FILES, SWITCHES, TRUST_IN_CODEX

# When somebody's own hook can keep a summary of a session, or give one.
AROUND_A_SESSION = ("SessionStart", "SessionEnd", "PreCompact", "PostCompact", "Stop", "UserPromptSubmit")
ABOUT_A_HANDOFF = re.compile(
    r"hand[-_ ]?(?:off|over)|resume[-_ ]?prompt|summar[iy]|recap"
    r"|(?:last|previous|earlier|next)[-_ ](?:session|conversation)",
    re.IGNORECASE,
)
IN_A_COMMAND = re.compile(r"""[^\s"'`;|&()<>=]+""")
OF_THE_COMPUTER = ("/bin/", "/usr/", "/sbin/", "/dev/")  # programs and devices that say nothing about a hook
MOST_OF_A_SCRIPT = 1_000_000  # bytes to read


def show_hooks(root: Path, environment: Mapping[str, str]) -> int:
    """
    Whether the switches have the hooks that they need, and which others seem to be about a handoff. home-setup runs it,
    so that no model has to open a settings file. What a company set isn't seen.
    """
    config = load_config_or_defaults(root)
    tool, _ = find_own_tool(environment)
    if not tool:
        raise SetupError("only an agent can run this, because it looks at the hooks of the tool that runs it.")
    hooks, closed = find_hooks(root, tool, environment)
    needs, is_well = explain_needs(hooks, config, tool)
    wrong = [
        f"Runs a command that home-keeper doesn't have for hooks: {name_hook(hook)}. It does nothing, and can stop"
        f" every message of the person. {OWN_COMMAND} hooks {tool} --write puts the right one in"
        f" {HOOK_FILES[tool]}."
        for hook in hooks
        if hook.is_ours() and not hook.is_right()
    ]
    others = [hook for hook in hooks if hook.event in AROUND_A_SESSION and not hook.is_ours()]
    about = {hook: is_about_a_handoff(hook, root, environment) for hook in others}
    lines = [f"Seems to be about a handoff too: {name_hook(hook)}." for hook in others if about[hook]]
    lines += [f"Nobody can tell what this one does: {name_hook(hook)}." for hook in others if about[hook] is None]
    lines += [f"Couldn't look in {file}." for file in closed]
    others_say = list(dict.fromkeys(lines)) or ["No other hook seems to be about a handoff."]
    show(f"the hooks of {TOOLS[tool]} here", [*needs, *wrong, *others_say, explain_clearing_up(config)])
    return 0 if is_well and not wrong else 1


def explain_needs(hooks: list[Hook], config: dict[str, Any], tool: str) -> tuple[list[str], bool]:
    """
    A line for each switch, and whether all that is switched on works.
    """
    switched_on = [switch for switch in SWITCHES if config["handoff"][switch]]
    if not switched_on:
        return ["The pick-up and the reminder are both switched off, so neither does anything."], True
    if not is_in_use(config):
        return [f'home-keeper itself is switched off, with "mode" in {CONFIG}, so nothing of the handoff works.'], False
    there = {
        hook.event
        for hook in hooks
        if hook.is_ours() and hook.is_right() and (hook.event != "SessionStart" or is_for_each_start(hook))
    }
    lines, is_well = [], True
    for switch, (name, events) in SWITCHES.items():
        missing = [event for event in events if event not in there]
        if switch not in switched_on:
            lines.append(f"The {name} is switched off.")
        elif missing:
            is_well = False
            lines.append(f"The {name} is switched on, but doesn't work yet. Missing here: {', '.join(missing)}.")
        else:
            lines.append(f"The {name} is switched on, and its hooks are there.")
    if is_well and tool == "codex":
        lines.append(TRUST_IN_CODEX)
    return lines, is_well


def is_for_each_start(hook: Hook) -> bool:
    return fits_each(hook.matcher, STARTS)


def name_hook(hook: Hook) -> str:
    return f"{hook.file}, on {hook.event}"


def is_about_a_handoff(hook: Hook, root: Path, environment: Mapping[str, str]) -> bool | None:
    """
    By its own words, or by those in the script that it runs. None when neither can be seen.
    """
    if ABOUT_A_HANDOFF.search(hook.text):
        return True
    folders = {
        "CLAUDE_PLUGIN_ROOT": hook.file.parent.parent,
        "PLUGIN_ROOT": hook.file.parent.parent,
        "CLAUDE_PROJECT_DIR": root,
        "HOME": Path.home(),
    }
    is_read, is_unseen = False, False
    for word in IN_A_COMMAND.findall(hook.text):
        path = re.sub(
            r"\$\{?(?:env:)?(\w+)\}?", lambda name: str(folders.get(name[1], environment.get(name[1], ""))), word
        )
        path = os.path.expanduser(straighten(path.rstrip("\\")))
        if path.startswith(OF_THE_COMPUTER):
            continue
        script = read_script(root / path)
        if script and ABOUT_A_HANDOFF.search(script):
            return True
        is_read = is_read or bool(script)
        is_unseen = is_unseen or (script is None and "/" in path)
    return None if is_unseen and not is_read else False


def read_script(file: Path) -> str | None:
    """
    Nothing when it isn't there, or when it isn't a text.
    """
    try:
        with file.open("rb") as script:
            content = script.read(MOST_OF_A_SCRIPT)
    except (OSError, ValueError):
        return None
    return None if b"\0" in content else content.decode(errors="replace")
