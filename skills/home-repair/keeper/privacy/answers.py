"""
Takes a yes from the person and carries it out, for names, findings and files.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import partial
from pathlib import Path
from typing import Any

from keeper.agent import is_run_by_an_agent, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import find_project
from keeper.files import find_shared_folder, read_as_git_does, write_whole
from keeper.git import find_main_folder, find_project_folder, git, split_names
from keeper.marks import mark_lines
from keeper.named_file import find_file
from keeper.person import explain_terminal, refuse_an_agent
from keeper.privacy.names import PrivateName, hide, hide_in_a_hook, make_fine
from keeper.privacy.undecided import make_findings_fine, read_privates
from keeper.privacy.yes import (
    FILE,
    FINDING,
    Fine,
    Yes,
    explain_yes,
    find_fine_files,
    find_unsaid,
    read_yes,
    split_files,
    write_yes,
)
from keeper.settings import CONFIG, is_hold_on, is_on, is_sweep_on, load_config
from keeper.wording import AROUND_A_YES, QUOTES, name_files, tidy


def say_fine_in_terminal(root: Path, words: list[str], environment: Mapping[str, str]) -> int:
    yes = read_yes(write_yes(words, ""))
    yes = yes and split_files(root, yes)
    if not yes or yes.project:
        raise SetupError(f"fine needs numbers, or {FINDING} and numbers, or {FILE} and a path")
    return say_fine(root, yes, environment)


def say_fine(root: Path, yes: Yes, environment: Mapping[str, str]) -> int:
    if is_run_by_an_agent(environment):
        fine = find_fine_files(root, load_config(root), yes.said) if yes.thing == FILE else {}
        if yes.thing == FILE and all(fine.get(file) for file in yes.said):
            print(f"home-keeper: the person said this already: {name_files(yes.said)} is fine.")
            return 0
        raise refuse_an_agent(explain_yes(yes.said, name_where_it_counts(root, yes.thing), yes.thing))
    print(settle(root, yes))
    return 0


def name_where_it_counts(root: Path, thing: str) -> str:
    """
    A yes to a private name is for the whole project. What a try-out found itself, and its files, are known only there.
    """
    return (find_main_folder(root) if thing else find_project_folder(root)).name


def settle(root: Path, yes: Yes) -> str:
    """
    Do what the person said. Returns what to tell them.
    """
    if yes.thing == FILE:
        return make_files_fine(root, yes.said)
    return make_findings_fine(root, yes.said) if yes.thing else make_fine(root, yes.said)


def take_yes(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    Change the list of names, or what is known of a finding or a file, when the person's message says so. Returns what
    to tell them.
    """
    yes = read_yes(str(event.get("prompt")))
    root = find_project(event) if yes else None
    if not (yes and root):
        return ""
    try:
        told = keep_yes(root, yes, environment)
    except SetupError as problem:
        what = "nothing was" if yes.thing else "the list of private names wasn't"
        told = f"{what} changed: {problem}"
    return told and f"home-keeper: {told}"


def keep_yes(root: Path, yes: Yes, environment: Mapping[str, str]) -> str:
    """
    Returns nothing where such a thing isn't checked: then it was a message like any other.
    """
    config = load_config(root)
    here = name_where_it_counts(root, yes.thing)
    yes = split_files(root, yes)
    is_checked = {FINDING: is_hold_on(root, config), FILE: is_sweep_on(config), "": is_on(config, "names")}
    if not (yes.thing or yes.project) and is_checked[FINDING]:
        waiting = {one.number for one in read_privates(root) if one.marks and not one.fine}
        if waiting.intersection(yes.said):
            raise SetupError(
                f'that can mean what the sweep found, or a private name. Type "{write_yes(yes.said, FINDING)}" for'
                f' what it found, or "{write_yes(yes.said, "")} in {here}" for the name'
            )
    if not is_checked[yes.thing]:
        return ""
    explain = partial(explain_terminal, write_yes(yes.said, yes.thing))
    if is_typed_by_an_agent(environment):
        raise refuse_an_agent(explain(here))
    before, found, after = tidy(yes.project).casefold().partition(tidy(here).casefold())
    if yes.project and (not found or before.strip(QUOTES) or after.strip(AROUND_A_YES)):
        typed = yes.project.strip(QUOTES)
        raise SetupError(f"this project is {here}, not {typed}. So {explain(typed)}")
    return settle(root, yes)


def make_files_fine(root: Path, files: list[str]) -> str:
    """
    Returns what to tell the person. The name of a file that Git ignores can be private, so that stays out of the
    settings, which others see.
    """
    missing = [file for file in files if not find_file(root, file)]
    if missing:
        raise SetupError(f"there is no file {hide_in_a_hook(root, ', '.join(missing))} here")
    said = {file: git(root, "hash-object", "--", file).decode().strip() for file in files}
    listing = ("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--")
    ignored = split_names(git(root, "--literal-pathspecs", *listing, *files))
    shared = {file: text for file, text in said.items() if file not in ignored}
    if shared:
        add_to_settings(root, "fine_files", shared)
    for file, text in said.items():
        one = Fine(file, text, mark_lines(root, read_as_git_does(root / file)), file in ignored)
        name = f"{text}-{mark_lines(root, file)[0]}.json"
        write_whole(find_shared_folder(root) / "fine" / name, one._asdict())
    percent = load_config(root)["sweep"]["ask_again_at_percent"]
    return (
        f"Fine in {find_main_folder(root).name} from now on: {hide_in_a_hook(root, name_files(said))}. The"
        f" sweep asks again once about {percent}% of it has changed. Something private in it needs a yes of its own."
        " Nothing more is needed for it."
        + (f" This is in {CONFIG} now, to commit with the rest." if shared else "")
        + (
            f" For {hide_in_a_hook(root, name_files(ignored))} it counts only on this computer, because Git ignores it."
            if ignored
            else ""
        )
    )


def add_to_settings(root: Path, name: str, added: dict[str, str]) -> None:
    """
    Only this setting is written anew. The rest stays as the person laid it out.
    """
    path = root / CONFIG
    try:
        text = path.read_bytes().decode()
        settings = json.loads(text)
        settings[name] = {**settings.get(name, {}), **added}
        entry = f'"{name}": ' + json.dumps(settings[name], indent=2, ensure_ascii=False).replace("\n", "\n  ")
        now = re.compile(rf'"{name}"\s*:\s*{{(?:"(?:[^"\\]|\\.)*"|[^"}}])*}}')
        rest = text.rstrip()[:-1].rstrip()  # without the last bracket
        new = now.sub(lambda _: entry, text, 1) if now.search(text) else f"{rest}{',' * (rest != '{')}\n  {entry}\n}}\n"
        path.write_bytes(new.encode())
    except (OSError, ValueError) as problem:
        raise SetupError(f"{CONFIG} can't be changed: {problem}") from None


def hold_unsaid(root: Path, config: dict[str, Any], hidden: list[PrivateName]) -> bool:
    """
    Once an entry is committed it counts, on every computer. So one that the person didn't say here has to wait for
    them, unless a merge brings it in.
    """
    unsaid = find_unsaid(root) if is_sweep_on(config) else []
    if unsaid:
        told = (
            f"home-keeper: this commit waits, because the settings call {name_files(unsaid)} fine, and the person"
            f" didn't say so here. Take it out of {CONFIG}, or ask the person."
            f" {explain_yes(unsaid, find_main_folder(root).name, FILE)}"
        )
        print(hide(told, hidden))
    return bool(unsaid)
