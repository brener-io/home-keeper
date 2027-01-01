"""
Finds everything that home-keeper put into a project, with for each part the step that takes it out.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import NamedTuple

from keeper.agent_hooks.git_hooks import HOOKS, REFUSES_WITHOUT_A_COPY
from keeper.agent_hooks.line_in_hook import take_lines_out, take_out
from keeper.agent_hooks.write import HOOK_FILES, open_settings, take_out_hooks, write_settings
from keeper.copies.install import KEEP_OUT, take_keep_out
from keeper.copies.state import NEXT, NO_CHANGE
from keeper.errors import SetupError
from keeper.git import (
    find_in_git_folder,
    find_main_folder,
    find_shared_git_folder,
    find_worktrees,
    git,
    read_setting,
    split_names,
)
from keeper.marks import SECRET
from keeper.model_use.yes import YES_TO_A_MODEL
from keeper.privacy.names import NAMES_SETTING
from keeper.removal.loss import Kept, find_kept, find_uncommitted
from keeper.removal.steps import clear, forget_setting, read, remove_file, rewrite
from keeper.settings import CONFIG, HOME, LOADED_WITHOUT_A_LINK, MODULES, STARTER, WORK
from keeper.skills import IN_A_PLACE, SKIPPED
from keeper.try_out_place import find_try_out
from keeper.wording import count_as, name_files

OWN_PARTS = (STARTER.name, MODULES.name, Path(CONFIG).name, Path(WORK).name, NEXT, *NO_CHANGE)
OWN_NAME = "home-"  # how the name of each of its skills starts
A_SKILL = "a skill of home-keeper, which stays. Only if the person asks for that too: npx skills remove"
START_OF_KEEP_OUT = KEEP_OUT.partition(".")[0]
CHANGED = "somebody changed home-keeper's part, so it stays. Take it out by hand: without home-keeper it can stop"
DOES_NOTHING = "It does nothing without home-keeper"
REFUSES = (
    "Home-keeper's line in it is an old one, which refuses every commit in a project without home-keeper, this one too."
    " Take that line out by hand"
)
NEEDED = "the hook may not run without home-keeper's line, so it stays. Take it out by hand: without home-keeper it"


class Step(NamedTuple):
    what: str
    do: Callable[[], None]


class Plan(NamedTuple):
    """
    The one list for what is shown and for what is done.
    """

    parts: list[Step]
    folders: list[Step]  # after the parts, with the settings and all that home-keeper kept
    stays: list[str]
    kept: list[Kept]  # nowhere else, so it needs a yes of its own
    here: int  # how many files only this computer has

    @property
    def goes(self) -> list[Step]:
        return [*self.parts, *self.folders]


def make_plan(root: Path, loses_changes: bool, env: Mapping[str, str]) -> Plan:
    """
    The hooks go first and the copy last: a hook without its copy can stop an agent, and a copy without hooks does
    nothing.
    """
    own, main = root.resolve(), find_main_folder(root)
    others = find_other_copies(own)
    goes, stays = find_agent_hooks(own, env)
    more, left, shared = find_git_hooks(own)
    goes += more
    stays += left
    more, left = find_rules_line(own)
    goes += more
    stays += left
    shared += find_git_settings(own)
    folders = [folder for folder in dict.fromkeys((own, main)) if (folder / HOME).is_dir()]
    if others:
        folders = [folder for folder in folders if folder != main]
        stays += explain_others(own, others, [*(step.what for step in shared), f"{main / WORK}: what is kept there"])
    else:
        goes += shared
    kept = [*(one for folder in folders for one in find_kept(folder)), *find_uncommitted(own)]
    but = set() if loses_changes else {file for one in kept for file in one.files}
    key = find_shared_git_folder(own) / SECRET
    if key.exists() and not others:
        if not loses_changes and any(one.needs_key for one in kept):
            stays.append(f"{key}: without it, nothing can read what the person said is fine")
        else:
            goes.append(Step(f"{key}: a key that only home-keeper uses", key.unlink))
    strange = {file for file in (own / HOME).glob("*") if file.name not in OWN_PARTS}
    stays += [f"{HOME}/{file.name}: home-keeper didn't put it there" for file in sorted(strange)]
    but |= strange | (set() if own in folders else {own / WORK})
    last = []
    if any(is_left(file, but) for file in (own / HOME).glob("*")):
        last.append(Step(f"{HOME}: home-keeper itself, its settings and what it kept", partial(clear, own, HOME, but)))
    if own != main and main in folders and any(is_left(file, but) for file in (main / WORK).glob("*")):
        last.append(Step(f"{main / WORK}: what home-keeper kept", partial(clear, main, WORK, but)))
    stays += find_mentions(own)
    if read_setting(own, "--get", NAMES_SETTING):
        stays.append(f"the list of private names, and its place in Git's settings: {NAMES_SETTING}")
    here = [file for folder in folders for file in (folder / WORK).rglob("*") if file.is_file()]
    return Plan(goes, last, stays, kept, len([file for file in here if file.name != ".gitignore"]))


def find_other_copies(root: Path) -> list[Path]:
    """
    The other folders of this project with a copy. Git's hooks, its settings and what is kept are for them too.
    """
    return [folder for folder in find_worktrees(root) if folder != root and (folder / HOME / STARTER.name).exists()]


def explain_others(root: Path, others: list[Path], shared: list[str]) -> list[str]:
    where = name_files(str(folder) for folder in others)
    stays = [f"{what}. The copy in {where} needs it too" for what in shared]
    one = find_try_out(root)
    if one and one.folder.resolve() in others:
        stays.append(f"the try-out in {one.folder}. Take that away first: home_keeper.py try-out remove")
    return stays


def is_left(path: Path, but: set[Path]) -> bool:
    """
    Whether there is something in it to take out. The note for Git in the work folder counts only when it is alone.
    """
    if path in but:
        return False
    if path.is_dir() and not path.is_symlink():
        parts = [part for part in path.iterdir() if part.name != ".gitignore"]
        return any(is_left(part, but) for part in parts) if parts else True
    return True


def find_agent_hooks(root: Path, env: Mapping[str, str]) -> tuple[list[Step], list[str]]:
    goes, stays = [], []
    for tool, name in HOOK_FILES.items():
        try:
            _, _, settings = open_settings(root, tool, env)
        except SetupError as problem:
            stays.append(f"the hooks in {name}, if there are any: {problem}")
            continue
        gone, left = take_out_hooks(settings)
        if gone:
            does = partial(remove_agent_hooks, root, tool, env)
            goes.append(Step(f"{name}: {count_as(len(gone), 'hook')} of home-keeper", does))
        if left:
            stays.append(f"{name}, the hook on {name_files(left)}: {CHANGED} your agent")
    return goes, stays


def remove_agent_hooks(root: Path, tool: str, env: Mapping[str, str]) -> None:
    """
    From the settings as they are at this moment, because the person can have saved them since the plan was made.
    """
    file, before, settings = open_settings(root, tool, env)
    if not take_out_hooks(settings)[0]:
        return
    if settings:
        write_settings(file, settings, before)
    else:
        remove_file(file)


def find_rules_line(root: Path) -> tuple[list[Step], list[str]]:
    goes, stays = [], []
    files = {(root / name).resolve(): name for name in reversed(LOADED_WITHOUT_A_LINK) if (root / name).is_file()}
    for file, name in files.items():
        if root not in file.parents:
            continue
        try:
            before = read(file)
        except OSError as problem:
            stays.append(f"{name}: the line about private details, if it is there: {problem.strerror}")
            continue
        now = take_keep_out(before)
        if now != before:
            goes.append(Step(f"{name}: the line about private details", partial(rewrite, file, take_keep_out)))
        elif START_OF_KEEP_OUT in before:
            stays.append(f"{name}: the line about private details, because somebody changed it")
    return goes, stays


def find_git_hooks(root: Path) -> tuple[list[Step], list[str], list[Step]]:
    """
    Those of this folder alone, what stays, and those that all folders of the project share.
    """
    goes, stays, shared = [], [], []
    for file in find_hook_files(root):
        before = read(file)
        now, without = take_out(before), take_lines_out(before)
        place = file.resolve()
        is_git = find_shared_git_folder(root) in place.parents
        if now != before:
            what = "only its own line" if now else "all of it"
            if now and without.has_nothing:
                what += ", with in its place a ':', which does nothing and keeps the hook whole"
            step = Step(f"{file}: {what}", partial(rewrite, file, take_out))
            if file.is_symlink():
                stays.append(f"{file}: it is a link to {place}. Take home-keeper's line out there by hand")
            elif is_git:
                shared.append(step)
            elif root in place.parents:
                goes.append(step)
            else:
                is_first = any(line.strip() == REFUSES_WITHOUT_A_COPY for line in before.splitlines())
                does = REFUSES if is_first else DOES_NOTHING
                stays.append(f"{file}: that folder isn't only this project's. {does}")
        if "home_keeper.py" in now:
            stays.append(f"{file}: {f'{NEEDED} can stop' if without.is_left else CHANGED} a commit or a push")
    return goes, stays, shared


def find_hook_files(root: Path) -> list[Path]:
    """
    Where Git looks for them, and those that a hook manager keeps in the project under the same names.
    """
    names = [hook.name for hook in HOOKS]
    asked = ("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--")
    kept = split_names(git(root, *asked, *(f":(glob)**/{name}" for name in names)))
    files = [*(find_in_git_folder(root, f"hooks/{name}") for name in names), *(root / path for path in kept)]
    return [file for file in dict.fromkeys(files) if file.is_file()]


def find_mentions(root: Path) -> list[str]:
    """
    What somebody else wrote and what would fail without home-keeper, such as the settings of a hook manager. The
    skills came in another way, so each of those is one line.
    """
    skills = find_own_skills(root)
    return [*find_users(root, skills), *(f"{skill}: {A_SKILL}" for skill in skills)]


def find_users(root: Path, skills: list[str]) -> list[str]:
    known = {*HOOK_FILES.values(), *(hook.name for hook in HOOKS)}
    try:
        found = git(root, "grep", "-lzF", "--untracked", "-e", STARTER.name, "--", f":(exclude){HOME}")
    except SetupError:  # which is also what Git says when no file has it
        return []
    return [
        f"{path}: it names {STARTER.name}, which is gone then. See if something there starts it"
        for path in split_names(found)
        if path not in known and Path(path).name not in known and not path.startswith(tuple(f"{it}/" for it in skills))
    ]


def find_own_skills(root: Path) -> list[str]:
    """
    Where Git looks, and in the folders of the agents, which Git may ignore. A skill that is there twice through a link
    is named once, by its own folder. Another skill can have such a name too, but only these are about home-keeper.
    """
    asked = ("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--")
    files = [root / path for path in split_names(git(root, *asked, f":(glob)**/skills/{OWN_NAME}*/SKILL.md"))]
    for folder in IN_A_PLACE:
        files += sorted((root / folder).glob(f"{OWN_NAME}*/SKILL.md"), key=lambda file: file.parent.is_symlink())
    found: dict[Path, str] = {}
    for file in files:
        if file.is_file() and b"home-keeper" in file.read_bytes():
            found.setdefault(file.resolve(), file.parent.relative_to(root).as_posix())
    return sorted(found.values())


def find_git_settings(root: Path) -> list[Step]:
    names = [name for name in (YES_TO_A_MODEL, SKIPPED) if read_setting(root, "--local", "--get-all", name)]
    return [Step(f"{name} in Git's settings", partial(forget_setting, root, name)) for name in names]
