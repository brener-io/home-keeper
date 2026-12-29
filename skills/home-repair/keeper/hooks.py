"""
The hooks that the switches need in the settings of an agent's tool.
"""

from __future__ import annotations

import glob
import json
import os
import re
import shutil
from collections.abc import Generator, Iterable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import TOOLS, find_own_tool, find_settings_folders, name_claude_settings
from keeper.errors import SetupError
from keeper.git import find_in_git_folder
from keeper.handoff import DAYS_TO_ANSWER
from keeper.paths import straighten
from keeper.records import pick
from keeper.settings import CONFIG, HOME, OWN_COMMAND, is_in_use, is_review_on, load_config, load_config_or_defaults
from keeper.wording import count_as, shorten_line, show

# What Git's hooks do first, because Windows often has no python3, or one that only opens a shop. The command follows.
FIND_PYTHON = (
    'for python in python3 python "py -3"; do '
    '$python -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1 </dev/null && exec $python'
)
NO_PYTHON = "because home-keeper needs Python 3.9 or newer and found none that works"

# The hooks of the handoff

# What each switch is called, and the moments that it needs a hook for.
SWITCHES = {
    "pick_up": ("pick-up", ("SessionStart", "UserPromptSubmit", "Stop")),
    "remind": ("reminder", ("SessionStart", "UserPromptSubmit")),
}
TRUST_IN_CODEX = """Codex runs none of them until the person has done this, and again whenever a hook changes:
  1. trust this project, when Codex asks
  2. type /hooks, and trust each one
  3. close Codex, and start Codex again
Whether that was done can't be seen from here."""
STARTS = ("startup", "clear", "compact")  # when a session begins or goes on without what was said
# When somebody's own hook can keep a summary of a session, or give one.
AROUND_A_SESSION = ("SessionStart", "SessionEnd", "PreCompact", "PostCompact", "Stop", "UserPromptSubmit")
ABOUT_A_HANDOFF = re.compile(
    r"hand[-_ ]?(?:off|over)|resume[-_ ]?prompt|summar[iy]|recap"
    r"|(?:last|previous|earlier|next)[-_ ](?:session|conversation)",
    re.IGNORECASE,
)
IN_A_COMMAND = re.compile(r"""[^\s"'`;|&()<>=]+""")
# How a hook runs this script, by its name or by a variable that holds it: "$keeper" hook. PowerShell can put its path
# together between brackets.
AS_A_HOOK = re.compile(r"""(?:home_keeper\.py|\$\{?\w+\}?)["'\\]*\)?\s+hook(?![\w-])""")
OF_THE_COMPUTER = ("/bin/", "/usr/", "/sbin/", "/dev/")  # programs and devices that say nothing about a hook
MOST_OF_A_SCRIPT = 1_000_000  # bytes to read
TOML_HEADER = re.compile(r"""^\s*\[\[?\s*([\w."'@/ -]+?)\s*\]\]?\s*(?:#.*)?$""", re.MULTILINE)
TOML_NAME = re.compile(r""""[^"]*"|'[^']*'|[\w-]+""")
TOML_EVENT = re.compile(r"^\s*([A-Z]\w+)\s*=", re.MULTILINE)
TOML_MATCHER = re.compile(r"""\bmatcher\s*=\s*["']([^"']*)["']""")


class Hook(NamedTuple):
    file: Path
    event: str
    matcher: str
    text: str  # all that was set for it. It can hold a key, so it is never shown

    def is_ours(self) -> bool:
        return "home_keeper.py" in self.text

    def is_right(self) -> bool:
        return bool(AS_A_HOOK.search(self.text))


class HookFile(NamedTuple):
    hooks: list[Hook]
    plugins: dict[str, bool]  # whether each is switched on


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


def explain_clearing_up(config: dict[str, Any]) -> str:
    old, last = (count_as(config["handoff"][name], "day") for name in ("old_after_days", "delete_after_days"))
    return (
        f"Whatever the switches say, saving a handoff deletes old ones: a used one after {old}"
        " (handoff.old_after_days), or sooner, when the session that got it saves its own. About one that was never"
        f" used, the person is asked after {old}. Without an answer it is deleted after {last}"
        f" (handoff.delete_after_days), and never less than {DAYS_TO_ANSWER} days after the question."
    )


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


def fits_each(matcher: str, names: Iterable[str]) -> bool:
    if matcher in ("", "*"):
        return True
    try:
        return all(re.fullmatch(matcher, name) for name in names)
    except re.error:
        return False


def name_hook(hook: Hook) -> str:
    return f"{hook.file}, on {hook.event}"


def find_hooks(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[list[Hook], list[Path]]:
    """
    Every hook that this tool runs here, and the files that can't be read.
    """
    claude, codex = find_settings_folders(environment)
    if tool == "claude":
        own, files = claude, list(name_claude_settings(root, environment))
    else:
        own, files = (
            codex,
            [place / name for place in (root / ".codex", codex) for name in ("hooks.json", "config.toml")],
        )
    hooks: list[Hook] = []
    closed: list[Path] = []
    plugins: dict[str, bool] = {}

    def look_in(file: Path) -> None:
        try:
            found = read_hook_file(file)
        except (FileNotFoundError, NotADirectoryError):
            return
        except (OSError, ValueError):
            closed.append(file)
            return
        hooks.extend(found.hooks)
        plugins.update({name: is_on for name, is_on in found.plugins.items() if name not in plugins})

    for file in files:  # the first one that has a plugin decides about it
        look_in(file)
    for name in [name for name, on in plugins.items() if on]:
        plugin, _, market = map(glob.escape, name.partition("@"))
        versions = list(own.glob(f"plugins/cache/{market}/{plugin}/*"))
        if versions:  # an older one can still be there
            look_in(max(versions, key=lambda folder: folder.stat().st_mtime) / "hooks/hooks.json")
    return hooks, closed


def read_hook_file(file: Path) -> HookFile:
    text = file.read_text(encoding="utf-8")
    if file.suffix == ".toml":
        return read_toml_hooks(file, text)
    settings = pick(json.loads(text), dict)
    hooks = [
        Hook(file, event, str(pick(group, dict).get("matcher") or ""), "\n".join(find_texts(hook)))
        for event, groups in pick(settings.get("hooks") or {}, dict).items()
        for group in pick(groups, list)
        for hook in pick(group, list, "hooks")
    ]
    return HookFile(hooks, pick(settings.get("enabledPlugins") or {}, dict))


def find_texts(data: object) -> Generator[str]:
    if isinstance(data, str):
        yield data
    elif isinstance(data, (dict, list)):
        for part in data.values() if isinstance(data, dict) else data:
            yield from find_texts(part)


def read_toml_hooks(file: Path, text: str) -> HookFile:
    """
    From Codex's config.toml. Python 3.9 can't read TOML by itself, so this knows only the ways in which hooks and
    plugins are written there.
    """
    top, *parts = TOML_HEADER.split(re.sub(r"^\s*#.*$", "", text, flags=re.MULTILINE))
    if re.search(r"^\s*hooks\s*[.=]", top, re.MULTILINE):
        raise ValueError("hooks in a form that isn't known here")
    hooks, plugins, matcher = [], {}, ""
    for header, body in zip(parts[::2], parts[1::2]):
        names = [name.strip("\"'") for name in TOML_NAME.findall(header)]
        if names[0] == "plugins" and len(names) == 2:
            plugins[names[1]] = not re.search(r"^\s*enabled\s*=\s*false", body, re.MULTILINE)
        elif names == ["hooks"]:
            _, *events = TOML_EVENT.split(body)
            hooks += [Hook(file, event, find_matcher(own), own) for event, own in zip(events[::2], events[1::2])]
        elif names[0] == "hooks" and len(names) == 2:
            matcher = find_matcher(body)
            hooks += [Hook(file, names[1], matcher, body)] if "command" in body else []
        elif names[0] == "hooks" and names[2:] == ["hooks"]:
            hooks.append(Hook(file, names[1], matcher, body))
    return HookFile(hooks, plugins)


def find_matcher(text: str) -> str:
    found = TOML_MATCHER.search(text)
    return found[1] if found else ""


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


# The hooks of every switch

HOOK_FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}  # that everybody on the project shares
SAVES, COMMANDS = "Write|Edit", "Bash|PowerShell"
# The events that each switch needs a hook for, and for which of the agent's tools. One hook for an event does for all.
NEEDS = {
    "rules.on_save": {"PostToolUse": SAVES},
    "rules.names": {"PreToolUse": COMMANDS, "UserPromptSubmit": ""},
    "setup.notice_skills": {"SessionStart": "", "UserPromptSubmit": ""},
    "sweep.after_reply": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES},
    "sweep.at_commit": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES, "PreToolUse": COMMANDS},
    **{f"handoff.{switch}": dict.fromkeys(events, "") for switch, (_, events) in SWITCHES.items()},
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


def explain_off(root: Path, config: dict[str, Any]) -> list[str]:
    """
    The switches that are off, and apart from those the ones that the settings don't have: nobody was asked about them.
    """
    if not is_in_use(config):
        return []
    off = [switch for switch in NEEDS if not is_switched_on(config, switch)]
    written = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    new = [switch for switch in off if switch.partition(".")[2] not in written.get(switch.partition(".")[0], {})]
    lines = {
        "switched off": [switch for switch in off if switch not in new],
        "off, and new since this project was set up, so nobody was asked yet": new,
    }
    return [f"{what}: {name_all(switches)}" for what, switches in lines.items() if switches]


def explain_no_hook(config: dict[str, Any], tool: str) -> dict[str, str]:
    """
    The switches that are on and get no hook here, each with the reason.
    """
    reasons = {}
    if tool == "codex":
        reasons["rules.on_save"] = "rules.on_save does nothing in Codex, which never says that a note was saved"
    if not config["setup"]["done"]:
        reasons["setup.notice_skills"] = (
            f"setup.notice_skills waits: setup.done isn't true in {HOME}/config.json yet. Setup sets it, and then this"
            " has to run again"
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
    """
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
        groups = hooks.setdefault(event, [])
        command = write_command(event, need, tool)
        ours = [(group, entry) for group in groups for entry in group["hooks"] if runs_home_keeper(entry)]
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
        for event, groups in hooks.items()
        if event not in needs and any(runs_home_keeper(entry) for group in groups for entry in group["hooks"])
    ]
    return changes, left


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


def runs_home_keeper(entry: dict[str, Any]) -> bool:
    command = str(entry.get("command"))
    return "home_keeper.py" in command and bool(AS_A_HOOK.search(command) or FROM_BEFORE.fullmatch(command))


def is_only_ours(entry: dict[str, Any]) -> bool:
    command = entry["command"]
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
        lines.append(f"all there, for {name_all(switches)}" if needs else "nothing that is switched on needs a hook")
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
        missing = [event for event, need in needs.items() if not is_heard(event, need, hooks.get(event, []))]
        switches = dict.fromkeys(switch for event in missing for switch in needs[event].switches)
        if missing:
            lines.append(
                f"no hook on {name_all(missing)} in {HOOK_FILES[tool]}, for {name_all(switches)}. It can be in a file"
                f" that I don't look in. If it isn't, this adds it: {OWN_COMMAND} hooks {tool} --write"
            )
    return lines


def is_heard(event: str, need: Need, groups: list[dict[str, Any]]) -> bool:
    """
    Whether one of these runs home-keeper, in whatever form, for at least one of the agent's tools that it is about.
    """
    names = [[tool] for tool in need.tools] or [STARTS if event == "SessionStart" else ()]
    return any(
        runs_home_keeper(entry)
        and AS_A_HOOK.search(entry["command"])
        and any(fits_each(str(group.get("matcher") or ""), some) for some in names)
        for group in groups
        for entry in group["hooks"]
    )


def name_all(names: Iterable[str]) -> str:
    *others, last = names
    return f"{', '.join(others)} and {last}" if others else last
