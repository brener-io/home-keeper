"""
Which skill sets are here, and what the person may want to know about them.
"""

from __future__ import annotations

import glob
import json
import posixpath
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import (
    SESSION_OF_A_COMMAND,
    count_agents,
    find_nearest_agent,
    find_settings_folders,
    is_run_by_an_agent,
    is_typed_by_an_agent,
    name_command,
)
from keeper.errors import SetupError
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Project, Told, find_switched_on
from keeper.files import open_work_folder, write_whole
from keeper.git import find_main_folder, git, read_setting, split_names
from keeper.open_work import TRACKER
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.read_hooks import read_hook_file
from keeper.records import pick
from keeper.settings import CONFIG, WORK, is_in_use, load_config, load_config_or_defaults
from keeper.wording import AROUND_A_YES, show

SKILL_LOCK = "skills-lock.json"  # where npx skills writes down what it installed
SAID_ABOUT_SKILLS = "skills.json"  # in the work folder
SKIPPED = "home-keeper.skip-skills"  # in Git's own settings: what the person said no to. Others on the project may not
SKIP = re.compile(  # the person's whole message, such as "skip skills 1 and 2"
    rf"[{AROUND_A_YES}]*(?:please )?skip ((?:the |all |both )*)skills?((?:(?:[ ,]|and)+\d+)*)"
    rf"(?:,? please)?[{AROUND_A_YES}]*",
    re.IGNORECASE,
)
KINDS_OF_NOTICE = {"new": "the skill set", "gone": "the skill set", "missing": "the skill"}
MATT_POCOCK = "mattpocock/skills"
HOME_KEEPER = "home-keeper"  # the last part of its own source, and its plugin. It is left out
LEFT_BEHIND = {".specify": "spec-kit", TRACKER: MATT_POCOCK}  # by a skill set, in the project
AS_A_PLUGIN = {"mattpocock-skills": MATT_POCOCK}  # the ones with another name when npx skills installs them
# An agent reads it. A path is private, and so can an address be that has a password in it.
SAFE_NAME = re.compile(r"(?![./]|.*//[^/]*@)[\w.@/:+-]{1,100}")
# How a skill says that it needs another one, by a name without a plugin before it. No other wording is sure.
CALLS_A_SKILL = re.compile(
    r"\b(?:call|use|invoke|calling|using|invoking)s? the Skill tool(?: once| twice)?,? (?:with|for)"
    r"((?:(?:,| and|, and)? (?:\"[\w-]+\"|`[\w-]+`|\*\*[\w-]+\*\*)(?![\w:]))+)",
    re.IGNORECASE,
)
# With one of these in the sentence, the skill can do without the other one, or the words are about something else.
NOT_SURE = re.compile(
    r"\b(?:if|unless|optional(?:ly)?|never|not|without|instead|or|may|might|can|could|example)\b|n't", re.I
)
SENTENCE_END = re.compile(r"(?<=[.!?:;])\s+|\n\s*\n|\n\s*(?:[-*]|\d+\.)\s")
IN_A_FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1", re.MULTILINE | re.DOTALL)
IN_BACKTICKS = re.compile(r"`[^`\n]*`")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
NAME_OF_A_SKILL = re.compile(r"""^name:\s*["']?([\w-]+)""", re.MULTILINE)
# These come with Claude Code itself, and no folder shows them.
BUILT_IN = (
    *("batch", "claude-api", "code-review", "debug", "init", "loop", "review", "run", "schedule", "security-review"),
    *("simplify", "update-config", "verify"),
)


class SkillSets(NamedTuple):
    now: list[str]  # what the settings have to say
    new: list[str]
    gone: list[str]


def find_signs(root: Path, environment: Mapping[str, str]) -> dict[str, bool]:
    """
    Each skill set that left a sign in the project, and whether it surely has skills. A plugin can have none, and that
    shows only on a computer where it is installed.
    """
    signs = {name: True for sign, name in LEFT_BEHIND.items() if (root / sign).exists()}
    signs.update({source: True for source in read_sources(root).values() if posixpath.basename(source) != HOME_KEEPER})
    for plugin in find_shared_plugins(root):
        name = AS_A_PLUGIN.get(plugin.partition("@")[0], plugin)
        if SAFE_NAME.fullmatch(plugin) and plugin.partition("@")[0] != HOME_KEEPER:
            signs[name] = signs.get(name, False) or has_skills(plugin, environment)
    return signs


def read_sources(root: Path) -> dict[str, str]:
    """
    Where each skill came from that npx skills installed in the project, as far as that can be shown.
    """
    file = root / SKILL_LOCK
    try:
        skills = pick(json.loads(file.read_text(encoding="utf-8")), dict, "skills") if file.is_file() else {}
        sources = {name: str(pick(skill, dict).get("source")) for name, skill in skills.items()}
    except (OSError, ValueError):
        raise SetupError(f"{SKILL_LOCK} can't be read") from None
    return {name: source for name, source in sources.items() if SAFE_NAME.fullmatch(source)}


def find_shared_plugins(root: Path) -> list[str]:
    """
    The ones that the project switches on for everybody.
    """
    plugins: dict[str, bool] = {}
    for file in (root / ".claude/settings.json", root / ".codex/config.toml"):
        with suppress(OSError, ValueError):  # not there, or for its own tool to complain about
            plugins.update(read_hook_file(file).plugins)
    return [name for name, is_switched_on in plugins.items() if is_switched_on]


def has_skills(plugin: str, environment: Mapping[str, str]) -> bool:
    name, _, market = map(glob.escape, plugin.partition("@"))
    folders = [own / "plugins/cache" for own in find_settings_folders(environment)]
    return any(any(folder.glob(f"{market}/{name}/*/skills/**/SKILL.md")) for folder in folders)


def find_changes(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> SkillSets:
    """
    What is installed beside what the settings say. A name that no sign can stand for is never called gone. What the
    person said no to stays as it is in the settings.
    """
    skipped = read_skipped(root)
    known = [str(name) for name in config["setup"]["skill_sets"]]
    signs = find_signs(root, environment)
    here = [name for name, is_sure in signs.items() if is_sure and f"new {name}" not in skipped]
    around = {**signs, **find_signs(find_main_folder(root), environment)}
    lost = [name for name in known if name not in around and f"gone {name}" not in skipped]
    gone = [name for name in lost if name in LEFT_BEHIND.values() or re.search("[/@]", name)]
    return SkillSets(
        now=sorted({*here, *known} - set(gone)),
        new=sorted(set(here) - set(known)),
        gone=[name for name in gone if SAFE_NAME.fullmatch(name)],
    )


def find_missing(root: Path, environment: Mapping[str, str]) -> dict[str, list[str]]:
    """
    Each skill that isn't here, and the project's own skills that need it. Those of a plugin are left to its tool, which
    knows what a plugin needs.
    """
    folders = (root / ".agents/skills", root / ".claude/skills", root / ".codex/skills")
    needed: dict[str, set[str]] = defaultdict(set)
    for file in [file for folder in folders for file in folder.glob("*/SKILL.md")]:
        for name in find_needs(file.read_text(encoding="utf-8", errors="replace")):
            needed[name].add(re.sub(r"[^\w.-]", "-", file.parent.name))  # an agent reads it, so it is no sentence
    missing = needed.keys() - set(BUILT_IN)
    missing -= find_names(root, environment) if missing else set()
    caches = [own / "plugins/cache" for own in find_settings_folders(environment)]
    return {
        name: sorted(needed[name])
        for name in sorted(missing)
        if not any(any(cache.glob(f"**/{name}/SKILL.md")) for cache in caches)
    }


def find_needs(text: str) -> set[str]:
    """
    The skills that this one can't do without.
    """
    text = IN_A_FENCE.sub("", FRONT_MATTER.sub("", text))
    text = IN_BACKTICKS.sub(lambda code: "" if " " in code[0] else code[0], text)
    sentences = [" ".join(sentence.split()) for sentence in SENTENCE_END.split(text) if "Skill tool" in sentence]
    return {
        name
        for sentence in sentences
        if not NOT_SURE.search(sentence)
        for names in CALLS_A_SKILL.findall(sentence)
        for name in re.findall(r"[\"`*]([\w-]{1,64})[\"`*]", names)
    }


def find_names(root: Path, environment: Mapping[str, str]) -> set[str]:
    """
    Every skill that an agent can load here, except from a plugin.
    """
    places = {root, find_main_folder(root)}
    claude, codex = find_settings_folders(environment)
    folders = [place / own / "skills" for place in places for own in (".agents", ".claude", ".codex")]
    folders += [Path.home() / ".agents/skills", claude / "skills", codex / "skills", codex / "skills/.system"]
    files = [file for folder in folders for file in folder.glob("*/SKILL.md")]
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", ":(glob)**/SKILL.md")
    files += [file for name in split_names(listed) if (file := root / name).is_file()]
    names = {file.parent.name for file in files}
    for file in files:
        top = FRONT_MATTER.match(file.read_text(encoding="utf-8", errors="replace"))
        names.update(NAME_OF_A_SKILL.findall(top[1]) if top else [])
    commands = [claude / "commands", *(place / ".claude/commands" for place in places)]
    return names.union(file.stem for folder in commands for file in folder.glob("**/*.md"))


def find_notices(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> dict[str, str]:
    """
    What the person may want to know about the skills here. The first part of each stays the same when its words change.
    """
    sets = find_changes(root, config, environment) if config["setup"]["done"] else SkillSets([], [], [])
    found = {f"new {name}": f"the skill set {name} is here, and the settings don't have it" for name in sets.new}
    found.update(
        {f"gone {name}": f"the skill set {name} is in the settings, and isn't here any more" for name in sets.gone}
    )
    for name, needed_by in find_missing(root, environment).items():
        found[f"missing {name}"] = explain_missing(root, name, needed_by)
    skipped = read_skipped(root)
    return {about: line for about, line in found.items() if about not in skipped}


def explain_missing(root: Path, name: str, needed_by: list[str]) -> str:
    first, *others = needed_by
    if len(others) > 1:
        others = [f"{others[0]} and {len(others) - 1} more"]
    needing = ", ".join(needed_by[:1] + others) if len(needed_by) > 2 else " and ".join(needed_by)
    source = read_sources(root).get(first)
    came = f". {first} came from {source}" if source else ""
    return f"the skill {name} isn't here, and {needing} need{'' if others else 's'} it{came}"


def show_skills(root: Path, environment: Mapping[str, str]) -> int:
    """
    home-setup runs it, so that setup and the hooks give the same answer.
    """
    is_installed = (root / CONFIG).exists()
    config = load_config_or_defaults(root)
    here = find_changes(root, config, environment).now
    is_right = here == sorted(config["setup"]["skill_sets"])
    found = find_notices(root, config, environment)
    numbers: dict[str, int] = {}
    with suppress(OSError):  # without a number, where nothing can be written, nobody can say no to it
        numbers = keep_said(root, found) if is_installed else {}
    show(
        "the skill sets here",
        [f"setup.skill_sets {'is right already:' if is_right else 'has to be'} {json.dumps(here)}."],
    )
    show("to put right", [f"{numbers[about]}: {line}" if numbers else line for about, line in found.items()])
    show("to leave alone", [f"the person said no to: {name_notices(read_skipped(root))}"] if read_skipped(root) else [])
    return 0


def notice_skills(root: Path, config: dict[str, Any], environment: Mapping[str, str], room: int = MOST_BYTES) -> Told:
    """
    What nobody said yet about the skills here. It is marked before it is said, so that it comes only once, at a start
    or at a commit. Where an agent started this one, nobody can answer, so it waits. Whatever goes wrong here stops
    neither, and home-setup tells it.
    """
    if not (is_in_use(config) and config["setup"]["done"] and config["setup"]["notice_skills"]):
        return NOTHING
    try:
        found = find_notices(root, config, environment)
        said = read_said(root)
        new = [about for about in found if about not in said][:MOST_WAITING]
        if not new or count_agents() > 1:
            return NOTHING
        told = explain_notices(root, dict(enumerate(map(found.__getitem__, new), len(said) + 1)), environment)
        if len(told.agent.encode()) > room:
            return NOTHING
        keep_said(root, new)
    except (SetupError, OSError):
        return NOTHING
    return told


def read_said(root: Path) -> dict[str, int]:
    """
    What was said about the skills here, in any worktree, and the number that it had.
    """
    try:
        said = pick(json.loads((find_main_folder(root) / WORK / SAID_ABOUT_SKILLS).read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):  # none yet, or damaged
        return {}
    return said if all(type(number) is int for number in said.values()) else {}


def keep_said(root: Path, found: Iterable[str]) -> dict[str, int]:
    said = read_said(root)
    new = [about for about in found if about not in said]
    said.update({about: number for number, about in enumerate(new, len(said) + 1)})
    write_whole(open_work_folder(find_main_folder(root)) / SAID_ABOUT_SKILLS, said)
    return said


def read_skipped(root: Path) -> list[str]:
    return read_setting(root, "--get-all", SKIPPED).splitlines()


def name_notices(notices: Iterable[str]) -> str:
    """
    From "missing tdd" to "the skill tdd".
    """
    return ", ".join(
        f"{KINDS_OF_NOTICE.get(kind, '')} {name}" for kind, _, name in (one.partition(" ") for one in notices)
    )


def take_skip(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    Leave alone from now on what the person's message names. Returns what to tell them.
    """
    said = SKIP.fullmatch(str(event.get("prompt")))
    if not said:
        return ""
    try:
        project = find_switched_on(event, is_in_use)
        waiting = find_waiting(project, environment) if project else {}
        if not project or not waiting:
            return ""  # a message like any other
        if is_typed_by_an_agent(environment):
            raise refuse_an_agent(explain_terminal(f"skills skip {min(waiting)}"))
        numbers = [int(number) for number in re.findall(r"\d+", said[2])]
        if not numbers and (len(waiting) == 1 or re.search("all|both", said[1], re.IGNORECASE)):
            numbers = list(waiting)
        return f"home-keeper: {skip(project.root, numbers, waiting)}"
    except (SetupError, OSError) as problem:
        return f"home-keeper: nothing was changed: {problem}"


def find_waiting(project: Project, environment: Mapping[str, str]) -> dict[int, str]:
    """
    What was said and is still so, by its number.
    """
    found = find_notices(project.root, project.config, environment)
    return {number: about for about, number in read_said(project.root).items() if about in found}


def skip(root: Path, numbers: list[int], waiting: dict[int, str]) -> str:
    """
    Kept in Git's settings on this computer: what is missing here can be there on another one.
    """
    if not numbers or set(numbers) - set(waiting):
        raise SetupError(f"say it with the numbers: {', '.join(map(str, sorted(waiting))) or 'none is waiting'}")
    chosen = [waiting[number] for number in dict.fromkeys(numbers)]
    for about in chosen:
        git(root, "config", "--local", "--add", SKIPPED, about)
    return f"left alone from now on, as the person said: {name_notices(chosen)}."


def skip_in_terminal(root: Path, numbers: list[int], environment: Mapping[str, str]) -> int:
    if is_run_by_an_agent(environment):
        raise refuse_an_agent(explain_typing(f"skip skills {numbers[0]}", f"skills skip {numbers[0]}"))
    print(skip(root, numbers, find_waiting(Project(root, load_config(root)), environment)))
    return 0


def explain_notices(root: Path, lines: dict[int, str], environment: Mapping[str, str]) -> Told:
    listed = "".join(f"\n- {number}: {line}." for number, line in lines.items())
    nearest = find_nearest_agent()
    in_codex = nearest.name == "codex" if nearest else SESSION_OF_A_COMMAND["codex"] in environment
    setup = name_command(root, in_codex, environment, "home-setup")
    no = f'"skip skills {" and ".join(map(str, lines))}"'
    return Told(
        f"home-keeper: about the skills in this project:{listed}\nAt the end of your next reply, whatever it is about,"
        f" tell the person this once, with both answers, and leave it to them. To put it right they type {setup}, which"
        f" changes nothing before their yes. For a no they type {no} as their whole message to you.",
        f"home-keeper: about the skills in this project:{listed}\nType {setup} to put it right, or {no} to leave it.",
    )
