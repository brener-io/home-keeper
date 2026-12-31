"""
Lists somebody's own hooks that are about a handoff: what each one does, and how to switch it off.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.agent import AGENTS, TOOLS, find_own_tool
from keeper.agent_hooks.read import Hook, find_hooks
from keeper.agent_hooks.script_work import GIVES, HANDOFF, REMINDS, SAVES
from keeper.agent_hooks.work import ABOUT_A_HANDOFF, Work, read_work
from keeper.errors import SetupError
from keeper.wording import join_words

# When somebody's own hook can keep a summary of a session, or give one, and what that moment is called.
AROUND_A_SESSION = {
    "SessionStart": "when a session starts",
    "SessionEnd": "when a session ends",
    "PreCompact": "just before a session is shortened",
    "PostCompact": "after a session was shortened",
    "Stop": "at the end of a reply",
    "UserPromptSubmit": "with each message of the person",
}
OTHER_MOMENTS = {"PreToolUse": "before a step of the agent", "PostToolUse": "after a step of the agent"}
STARTS = {
    "startup": "when a new session starts",
    "resume": "when an earlier session is opened again",
    "clear": "after /clear",
    "compact": "after a session was shortened",
}
# What a hook can't do at a moment, because nobody gets what it prints there.
NOT_THEN = {
    **dict.fromkeys(("PreCompact", "PostCompact", "Stop", "SubagentStop"), {GIVES}),
    "SessionEnd": {GIVES, REMINDS},
}
ORDER = (SAVES, GIVES, REMINDS)


class OldHook(NamedTuple):
    number: int  # in the list that the person sees
    tool: str
    hook: Hook
    place: str  # which one it is, when there are more in one file for one moment
    work: Work


def name_tool_at_work(environment: Mapping[str, str]) -> str:
    tool, _ = find_own_tool(environment)
    if not tool:
        raise SetupError("only an agent can run this, because it looks at the hooks of the tool that runs it.")
    return tool


def find_old_hooks(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[list[OldHook], list[Path]]:
    """
    Those of both tools, with the tool that runs this first, and the settings files that can't be read. HomeKeeper's own
    aren't in it. One of which nothing can be seen is, at a moment when a handoff can be made or given.
    """
    found: list[OldHook] = []
    closed: list[Path] = []
    for one in (tool, *(other for other in AGENTS if other != tool)):
        hooks, not_read = find_hooks(root, one, environment)
        closed += not_read
        there = Counter((hook.file, hook.event) for hook in hooks)
        before = Counter[tuple[Path, str]]()
        for hook in hooks:
            place = (hook.file, hook.event)
            before[place] += 1
            if hook.is_ours():
                continue
            work = read_work(hook.command, root, name_folders(hook, root, environment))
            if is_listed(hook, work):
                which = f"number {before[place]} of the {there[place]} there" if there[place] > 1 else ""
                found.append(OldHook(len(found) + 1, one, hook, which, work))
    return found, closed


def name_folders(hook: Hook, root: Path, environment: Mapping[str, str]) -> dict[str, str]:
    """
    The variables that a hook can name a file with.
    """
    plugin = str(hook.plugin) if hook.plugin else ""
    own = {"CLAUDE_PLUGIN_ROOT": plugin, "PLUGIN_ROOT": plugin} if plugin else {}
    named = {
        name: environment[name] for name in ("USERPROFILE", "CLAUDE_CONFIG_DIR", "CODEX_HOME") if name in environment
    }
    return {**named, "HOME": str(Path.home()), "CLAUDE_PROJECT_DIR": str(root), "PWD": str(root), **own}


def is_listed(hook: Hook, work: Work) -> bool:
    if hook.event in AROUND_A_SESSION:
        return work.is_about is None or work.is_about or bool(ABOUT_A_HANDOFF.search(hook.text))
    # At any other moment "summary" is mostly about something else.
    return bool(work.does or HANDOFF.search(hook.text))


def explain_old_hook(old: OldHook) -> str:
    hook = old.hook
    where = ", ".join(filter(None, [f"{hook.file}, on {hook.event}", say_when(hook), old.place]))
    return f"Old hook {old.number}: {where}, in {TOOLS[old.tool]}. {say_what(old)} To switch it off, {say_how(old)}."


def say_when(hook: Hook) -> str:
    if hook.event == "SessionStart" and hook.matcher not in ("", "*"):
        try:
            fits = [when for start, when in STARTS.items() if re.fullmatch(hook.matcher, start)]
        except re.error:
            fits = []
        if len(fits) < len(STARTS):
            return join_words(fits)
    return {**AROUND_A_SESSION, **OTHER_MOMENTS}.get(hook.event, "")


def say_what(old: OldHook) -> str:
    does = [one for one in ORDER if one in find_what_it_does(old)]
    said = [f"It {join_words(does)}." if does else "Nobody can tell what this one does."]
    if len(does) > 1:
        said.append("Which of these it does then, nobody can tell.")
    if old.work.besides:
        said.append(f"{'It also' if does else 'All that can be seen: it'} {join_words(sorted(old.work.besides))}.")
    if does and not old.work.is_all_read:
        said.append("A part of it can't be read from here, so it may do more.")
    return " ".join(said)


def find_what_it_does(old: OldHook) -> frozenset[str]:
    """
    Of all that its script can do with a handoff, what is possible at the moment of this hook.
    """
    return old.work.does - NOT_THEN.get(old.hook.event, set())


def say_how(old: OldHook) -> str:
    if old.tool == "codex":
        return "type /hooks in Codex, and switch it off there"
    if old.hook.plugin:
        name = old.hook.plugin.parent.name
        return f"type /plugin in Claude Code, and switch off the plugin {name}. That stops all of that plugin"
    return "take this hook out of that file"
