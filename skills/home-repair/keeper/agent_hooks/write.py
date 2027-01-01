"""
The hooks that the switches need, in the settings of an agent's tool.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import TOOLS, find_own_tool, find_settings_folders
from keeper.agent_hooks.git_hooks import FIND_PYTHON, NO_PYTHON
from keeper.agent_hooks.read import AS_A_HOOK, STARTS, fits_each
from keeper.errors import SetupError
from keeper.git import find_in_git_folder
from keeper.own_project import refuse_in_own_worktree
from keeper.records import pick
from keeper.settings import HOME, OWN_COMMAND, find_unwritten, is_in_use, is_review_on, is_saving_on, load_config
from keeper.try_out_place import refuse_in_try_out
from keeper.wording import join_words, shorten_line, show

HOOK_FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}  # that everybody on the project shares
TRUST_IN_CODEX = """Codex runs none of them until the person has done this, and again whenever a hook changes:
  1. trust this project, when Codex asks
  2. type /hooks, and trust each one
  3. close Codex, and start Codex again
Whether that was done can't be seen from here."""
# What each switch is called, and the moments that it needs a hook for.
SWITCHES = {
    "pick_up": ("pick-up", ("SessionStart", "UserPromptSubmit", "Stop")),
    "remind": ("reminder", ("SessionStart", "UserPromptSubmit")),
    "save_by_itself": ("automatic handoff", ("SessionStart", "UserPromptSubmit", "Stop")),
}
# The hooks that can ask for a handoff, beside another one on the same event. The agent waits for these, because one
# that runs beside it can't ask it for anything. A long job is mostly commands, so they are for each of its tools.
TO_SAVE = {"Stop, to save a handoff": "Stop", "PostToolUse, to save a handoff": "PostToolUse"}
SAVES, COMMANDS = "Write|Edit", "Bash|PowerShell"
# The events that each switch needs a hook for, and for which of the agent's tools. One hook for an event does for all,
# but for TO_SAVE.
NEEDS = {
    "rules.on_save": {"PostToolUse": SAVES},
    "rules.names": {"PreToolUse": COMMANDS, "UserPromptSubmit": ""},
    "setup.notice_skills": {"SessionStart": "", "UserPromptSubmit": ""},
    "setup.notice_new": {"SessionStart": ""},
    "setup.renew_copy": {"SessionStart": ""},
    "sweep.after_reply": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES},
    "sweep.at_commit": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES, "PreToolUse": COMMANDS},
    **{f"handoff.{switch}": dict.fromkeys(events, "") for switch, (_, events) in SWITCHES.items()},
    "handoff.save_by_itself": dict.fromkeys((*SWITCHES["save_by_itself"][1], *TO_SAVE), ""),
    "review.before_push": {"PreToolUse": f"{COMMANDS}|Skill", "UserPromptSubmit": "", "SessionStart": ""},
}
RUN_IN_CLAUDE = (
    f'keeper="$CLAUDE_PROJECT_DIR/{HOME}/home_keeper.py"; [ -f "$keeper" ] || exit 0; {FIND_PYTHON} "$keeper" hook; '
    f'done; echo "home-keeper: this wasn\'t checked, {NO_PYTHON}." >&2; exit 1'
)
RUN_IN_CODEX = (
    f'keeper="$(git rev-parse --show-toplevel)/{HOME}/home_keeper.py"; [ ! -f "$keeper" ] || python3 "$keeper" hook'
)
RUN_IN_CODEX_ON_WINDOWS = (
    f"$ErrorActionPreference = 'Stop'; $keeper = \"$(git rev-parse --show-toplevel)/{HOME}/home_keeper.py\"; "
    "if (Test-Path $keeper) { py -3 $keeper hook; exit $LASTEXITCODE }"
)
WAKE_CLAUDE = RUN_IN_CLAUDE.replace(" hook;", " hook --wake;")
SAVE_IN_CLAUDE, SAVE_IN_CODEX, SAVE_IN_CODEX_ON_WINDOWS = (
    command.replace(" hook", " hook --save") for command in (RUN_IN_CLAUDE, RUN_IN_CODEX, RUN_IN_CODEX_ON_WINDOWS)
)
SET_BY_US = ("type", "command", "commandWindows", "async", "asyncRewake")
# The commands that home-keeper had for its hooks before, and one that somebody copied with a slip: "hooks". With
# anything more in it, somebody else wrote a part.
KEEPER = r'"(?:\$CLAUDE_PROJECT_DIR|\$\(git rev-parse --show-toplevel\))/\.home-keeper/home_keeper\.py"'
FROM_BEFORE = re.compile(
    rf'(?:keeper={KEEPER}; )?(?:\[ ! -f (?:{KEEPER}|"\$keeper") \] \|\| )?'
    rf'(?:python3?|py -3) (?:{KEEPER}|"\$keeper") hooks?(?: --wake)?'
)


class Need(NamedTuple):
    switches: list[str]
    tools: list[str]  # of the agent, such as Bash. None for an event that isn't about one


class Off(NamedTuple):
    asked: list[str]
    new: list[str]


def find_events(config: dict[str, Any], tool: str) -> dict[str, Need]:
    """
    For each event, the switches that are on and need a hook for it.
    """
    needs: dict[str, Need] = {}
    without = explain_no_hook(config, tool)
    for switch, events in NEEDS.items():
        if not is_switched_on(config, switch) or switch in without:
            continue
        for event, tools in events.items():
            need = needs.setdefault(event, Need([], []))
            need.switches.append(switch)
            need.tools.extend(one for one in tools.split("|") if one and one not in need.tools)
    return needs


def is_switched_on(config: dict[str, Any], switch: str) -> bool:
    group, _, name = switch.partition(".")
    return is_in_use(config) and bool(config[group][name])


def find_off(root: Path, config: dict[str, Any]) -> Off:
    """
    The switches that are off, and apart from those the ones that the settings don't have: nobody was asked about them.
    """
    if not is_in_use(config):
        return Off([], [])
    # The automatic handoff does the work of the other two, so with that on they aren't off for the person.
    done_already = ("handoff.pick_up", "handoff.remind") if is_saving_on(config) else ()
    off = [switch for switch in NEEDS if not is_switched_on(config, switch) and switch not in done_already]
    new = find_unwritten(root, off)
    return Off([switch for switch in off if switch not in new], new)


def explain_off(root: Path, config: dict[str, Any]) -> list[str]:
    off = find_off(root, config)
    lines = {
        "switched off": off.asked,
        "off, and new since this project was set up, so nobody was asked yet": off.new,
    }
    return [f"{what}: {join_words(switches)}" for what, switches in lines.items() if switches]


def explain_no_hook(config: dict[str, Any], tool: str) -> dict[str, str]:
    """
    The switches that are on and get no hook here, each with the reason.
    """
    reasons = {}
    if tool == "codex":
        reasons["rules.on_save"] = "rules.on_save does nothing in Codex, which never says that a note was saved"
    if not config["setup"]["done"]:
        for switch in ("setup.notice_skills", "setup.notice_new"):
            reasons[switch] = (
                f"{switch} waits: setup.done isn't true in {HOME}/config.json yet. Setup sets it, and then this has"
                " to run again"
            )
    return {switch: reason for switch, reason in reasons.items() if is_switched_on(config, switch)}


def explain_no_push_file(root: Path, config: dict[str, Any]) -> list[str]:
    """
    The review has a file in Git's own folder too, for a push by hand. Only install writes that one.
    """
    path = find_in_git_folder(root, "hooks/pre-push")
    there = path.exists() and "home_keeper.py check --push" in path.read_text(encoding="utf-8", errors="replace")
    if there or not is_review_on(config):
        return []
    run = f"{OWN_COMMAND} install ."
    return [
        f"review.before_push: no reminder for a push by hand in {path}. Run {run} too, unless a hook manager has it"
    ]


def write_command(event: str, need: Need, tool: str) -> dict[str, Any]:
    """
    What home-keeper sets in its hook. A reply never waits at its end, and with the sweep that can wake the agent.
    Only the hook that can ask for a handoff is waited for, and it is quick.
    """
    if event in TO_SAVE:
        in_codex = {"command": SAVE_IN_CODEX, "commandWindows": SAVE_IN_CODEX_ON_WINDOWS}
        return {"type": "command", **(in_codex if tool == "codex" else {"command": SAVE_IN_CLAUDE})}
    if tool == "codex":
        beside = {"async": True} if event == "Stop" else {}
        return {"type": "command", "command": RUN_IN_CODEX, "commandWindows": RUN_IN_CODEX_ON_WINDOWS, **beside}
    if event != "Stop":
        return {"type": "command", "command": RUN_IN_CLAUDE}
    if any(switch.startswith("sweep.") for switch in need.switches):
        return {"type": "command", "command": WAKE_CLAUDE, "asyncRewake": True}
    return {"type": "command", "command": RUN_IN_CLAUDE, "async": True}


class HookChange(NamedTuple):
    what: str  # "add" or "renew"
    hook: str


def fit_hooks(settings: dict[str, Any], needs: dict[str, Need], tool: str) -> tuple[list[HookChange], list[str]]:
    """
    Give the settings of the tool the hooks that it needs, and leave all that somebody else wrote in them. Returns what
    that changed, and what it left for the person to look at.
    """
    changes, left = [], []
    hooks = settings.setdefault("hooks", {}) if needs else settings.get("hooks", {})
    for event, need in needs.items():
        groups = hooks.setdefault(find_event(event), [])
        command = write_command(event, need, tool)
        ours = [(group, entry) for group in groups for entry in group["hooks"] if is_ours_for(event, entry)]
        if not ours:
            groups.append({**set_matcher("|".join(need.tools)), "hooks": [command]})
            changes.append(HookChange("add", name_event(event, "|".join(need.tools))))
        for group, entry in ours:
            if not is_only_ours(entry):
                left.append(f"left {event} as it is, because its command does more than home-keeper's")
                continue
            before = str(group.get("matcher") or "")
            matcher = widen(before, event, need.tools)
            now = {**command, **{name: value for name, value in entry.items() if name not in SET_BY_US}}
            if (matcher, now) == (before, entry):
                continue
            changes.append(HookChange("renew", name_event(event, matcher)))
            if matcher != before and len(group["hooks"]) > 1:  # the others in it keep theirs
                group["hooks"].remove(entry)
                groups.append({**set_matcher(matcher), "hooks": [now]})
                continue
            group["hooks"][group["hooks"].index(entry)] = now
            if matcher != before:
                group.pop("matcher", None)
                group.update(set_matcher(matcher))
    left += [
        f"{event} is there, and nothing that is switched on needs it. It does nothing, so I left it"
        for event in [*hooks, *(name for name in TO_SAVE if find_event(name) in hooks)]
        if event not in needs
        and any(is_ours_for(event, entry) for group in hooks[find_event(event)] for entry in group["hooks"])
    ]
    return changes, left


def take_out_hooks(settings: dict[str, Any]) -> tuple[list[str], list[str]]:
    """
    Take home-keeper's hooks out of the settings of the tool, and nothing that somebody else wrote. Returns the events
    of those that went, and of those that somebody changed.
    """
    gone, left = [], []
    hooks = settings.get("hooks", {})
    for event, groups in list(hooks.items()):
        for group in list(groups):
            for entry in [entry for entry in group["hooks"] if runs_home_keeper(entry)]:
                if not is_only_ours(entry):
                    left.append(event)
                    continue
                group["hooks"].remove(entry)
                gone.append(event)
                if not group["hooks"]:
                    groups.remove(group)
        if event in gone and not groups:
            del hooks[event]
    if gone and not hooks:
        del settings["hooks"]
    return gone, left


def set_matcher(matcher: str) -> dict[str, str]:
    return {"matcher": matcher} if matcher else {}


def name_event(event: str, matcher: str) -> str:
    return f"{event}, for {matcher}" if matcher else event


def widen(matcher: str, event: str, tools: list[str]) -> str:
    """
    A matcher that lets the hook run for each of these, and for all that it ran for before.
    """
    if event == "SessionStart":
        return matcher if fits_each(matcher, STARTS) else ""
    return "|".join([matcher, *(tool for tool in tools if not fits_each(matcher, [tool]))])


def find_event(event: str) -> str:
    """
    What the tool calls it.
    """
    return TO_SAVE.get(event, event)


def name_need(event: str, command: str) -> str:
    """
    What NEEDS calls the moment of a hook that runs this. One that saves doesn't do the work of the other one there.
    """
    return next((need for need, own in TO_SAVE.items() if own == event and " hook --save" in command), event)


def is_ours_for(event: str, entry: dict[str, Any]) -> bool:
    """
    One that runs home-keeper, and not the other one on the same event.
    """
    return runs_home_keeper(entry) and (" hook --save" in entry["command"]) == (event in TO_SAVE)


def runs_home_keeper(entry: dict[str, Any]) -> bool:
    command = str(entry.get("command"))
    return "home_keeper.py" in command and bool(AS_A_HOOK.search(command) or FROM_BEFORE.fullmatch(command))


def is_only_ours(entry: dict[str, Any]) -> bool:
    command = entry["command"]
    if command in (SAVE_IN_CLAUDE, SAVE_IN_CODEX):
        return entry.get("commandWindows", SAVE_IN_CODEX_ON_WINDOWS) == SAVE_IN_CODEX_ON_WINDOWS
    is_known = command in (RUN_IN_CLAUDE, WAKE_CLAUDE, RUN_IN_CODEX) or FROM_BEFORE.fullmatch(command)
    return bool(is_known) and entry.get("commandWindows", RUN_IN_CODEX_ON_WINDOWS) == RUN_IN_CODEX_ON_WINDOWS


def find_hook_file(root: Path, tool: str, environment: Mapping[str, str]) -> Path:
    """
    The one that the project shares. What belongs to the person is never opened, also not through a link.
    """
    file = (root / HOOK_FILES[tool]).resolve()
    own = [folder.resolve() for folder in find_settings_folders(environment)]
    if root.resolve() not in file.parents:
        raise SetupError(f"{HOOK_FILES[tool]} is a link to a file outside this project, so I left it alone.")
    if file.parent in own:
        raise SetupError(f"{HOOK_FILES[tool]} here is in the folder with your own settings, so I left it alone.")
    return file


def read_settings(text: str) -> dict[str, Any]:
    """
    A ValueError when it isn't as the tool wants it. Of a name that is there twice, one would get lost.
    """

    def take_once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        if len(dict(pairs)) != len(pairs):
            raise ValueError("a name is there twice")
        return dict(pairs)

    settings = pick(json.loads(text, object_pairs_hook=take_once), dict)
    for groups in pick(settings.get("hooks", {}), dict).values():
        for group in pick(groups, list):
            for entry in pick(group, list, "hooks"):
                pick(entry, dict)
    return settings


def open_settings(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[Path, str, dict[str, Any]]:
    """
    The file, its text and what that holds. The last two are empty when there is none yet.
    """
    file = find_hook_file(root, tool, environment)
    if not file.exists():
        return file, "", {}
    try:
        text = file.read_bytes().decode()
        return file, text, read_settings(text)
    except (OSError, ValueError) as error:
        why = shorten_line(str(error))
        raise SetupError(f"{HOOK_FILES[tool]} can't be read as settings, so I left it alone: {why}") from None


def write_settings(file: Path, settings: dict[str, Any], before: str) -> None:
    """
    In the shape that the file had, so that the person sees only what is new.
    """
    space = re.search(r'\n([ \t]+)"', before)
    text = json.dumps(settings, indent=space[1] if space else 2, ensure_ascii=False)
    text += "\n" if before.endswith("\n") or not before else ""
    text = text.replace("\n", "\r\n") if "\r\n" in before else text
    file.parent.mkdir(exist_ok=True)
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    part.write_bytes(text.encode())
    if before:
        shutil.copymode(file, part)
    part.replace(file)


def run_hooks(root: Path, tool: str | None, writes: bool, environment: Mapping[str, str]) -> int:
    """
    Show which hooks the switches need, or write them. home-setup runs it, so that no model has to copy one.
    """
    if writes:
        refuse_in_own_worktree(root)
        refuse_in_try_out(root)
    command = f"{OWN_COMMAND} hooks"
    tool = tool or find_own_tool(environment)[0]
    if not tool:
        raise SetupError(
            f"nobody can tell which agent runs this. Say whose hooks: {command} claude, or {command} codex"
        )
    name = HOOK_FILES[tool]
    config = load_config(root)
    needs = find_events(config, tool)
    file, before, settings = open_settings(root, tool, environment)
    changes, left = fit_hooks(settings, needs, tool)
    if changes and writes:
        try:
            write_settings(file, settings, before)
        except OSError as error:
            raise SetupError(f"{name} can't be written, so nothing was changed: {error.strerror}") from None
    lines = [f"{f'{what}ed' if writes else f'would {what}'} {hook}" for what, hook in changes]
    if not changes or writes:
        switches = dict.fromkeys(switch for need in needs.values() for switch in need.switches)
        lines.append(f"all there, for {join_words(switches)}" if needs else "nothing that is switched on needs a hook")
    lines += [*explain_no_hook(config, tool).values(), *explain_no_push_file(root, config), *left]
    lines += explain_off(root, config)
    show(f"the hooks of {TOOLS[tool]} here, in {name}", lines)
    if changes and not writes:
        print(f"Nothing is written yet. This writes it: {command} {tool} --write")
    elif needs and tool == "codex":
        print(TRUST_IN_CODEX)
    return 0


def explain_missing_hooks(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> list[str]:
    """
    A line for each tool with a switch that is on and has no hook in the project's file. It can have one elsewhere, so
    this says only what was seen.
    """
    own = find_own_tool(environment)[0]
    used = [tool for tool, file in HOOK_FILES.items() if (root / file).exists()]
    lines = []
    for tool in [own] if own else used or HOOK_FILES:
        needs = find_events(config, tool)
        try:
            hooks = open_settings(root, tool, environment)[2].get("hooks", {}) if needs else {}
        except SetupError as problem:
            lines.append(str(problem))
            continue
        missing = [
            event for event, need in needs.items() if not is_heard(event, need, hooks.get(find_event(event), []))
        ]
        switches = dict.fromkeys(switch for event in missing for switch in needs[event].switches)
        if missing:
            lines.append(
                f"no hook on {join_words(missing)} in {HOOK_FILES[tool]}, for {join_words(switches)}. It can be in a"
                f" file that I don't look in. If it isn't, this adds it: {OWN_COMMAND} hooks {tool} --write"
            )
    return lines


def is_heard(event: str, need: Need, groups: list[dict[str, Any]]) -> bool:
    """
    Whether one of these runs home-keeper, in whatever form, for at least one of the agent's tools that it is about.
    """
    names = [[tool] for tool in need.tools] or [STARTS if event == "SessionStart" else ()]
    return any(
        is_ours_for(event, entry)
        and AS_A_HOOK.search(entry["command"])
        and any(fits_each(str(group.get("matcher") or ""), some) for some in names)
        for group in groups
        for entry in group["hooks"]
    )
