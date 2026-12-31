"""
What is wrong in the project, in a commit, or in a note that an agent just saved, and whether that holds the commit.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import find_own_tool
from keeper.agent_hooks.write import explain_missing_hooks
from keeper.copies.in_git import explain_half_copy
from keeper.errors import SetupError
from keeper.exceptions import show_new_exceptions
from keeper.files import find_place
from keeper.git import find_root
from keeper.model_use.cost import record_held
from keeper.note_files.cleanup import remove_old_copies
from keeper.note_files.rules import (
    explain_working_files,
    find_links,
    find_problems,
    find_refused,
    find_sources,
    last_changes,
    notes_in_last_commit,
    notes_on_disk,
    notes_staged,
    split_new_from_old,
    without_ignored,
)
from keeper.paths import is_note
from keeper.privacy.answers import hold_unsaid
from keeper.privacy.names import check_message, check_names, hide, read_private_or_say
from keeper.privacy.outgoing import hold_private
from keeper.reviews.before_push import say_at_commit
from keeper.settings import CONFIG, is_on, load_config, load_config_or_defaults
from keeper.skills import notice_skills
from keeper.wording import count_as, count_note, shorten_line, show


def check(root: Path, staged: bool) -> int:
    config = load_config(root)
    hidden = check_names(root) if staged and is_on(config, "names") else []
    if staged:
        remove_old_copies(root)
        show_new_exceptions(root, config, hidden)
    is_held = bool(hidden)
    if staged:
        try:
            is_held = hold_unsaid(root, config, hidden) or is_held
            is_held = hold_private(root, config, hidden) or is_held
        except (SetupError, OSError) as problem:
            print(f"home-keeper: this commit wasn't checked for private things: {shorten_line(str(problem))}.")
    if staged and not is_held:  # one that waits has enough to say, and this comes only once
        # In the words for the person, who may read it in their own terminal
        told = notice_skills(root, config, os.environ).person
        once = "Tell the person this at the end of your reply, because it comes only once."
        print(f"{told}\n{once}\n" if told else "", end="")
    if config["mode"] == "off" or (staged and not is_on(config, "on_commit")):
        return 1 if is_held else 0
    if staged and (half := explain_half_copy(root)):
        print(f"home-keeper: {half}")
    notes = notes_staged(root) if staged else notes_on_disk(root)
    now = explain_working_files(root, find_problems(notes, config), config)
    new, old = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    refused = find_refused(now, new, config)
    show("refused", [hide(message, hidden) for message in refused])
    show("warning only", [hide(message, hidden) for message in new if message not in refused])
    if not staged:
        show("already there (these may only get better)", old)
        if not now:
            print(f"home-keeper: all clear, {len(notes)} files read")
        if is_on(config, "names"):
            read_private_or_say(root)
        show("the hooks of what is switched on", explain_missing_hooks(root, config, os.environ))
    return 1 if refused or is_held else 0


def check_commit(root: Path, environment: Mapping[str, str]) -> int:
    held = check(root, staged=True)
    if held:
        record_held(root, "commit", *find_own_tool(environment))
    else:
        say_at_commit(root, environment)
    return held


def check_message_of_commit(root: Path, message: Path, environment: Mapping[str, str]) -> int:
    edited = environment.get("GIT_EDITOR") != ":"  # git says so when it opened no editor
    held = check_message(root, message, edited)
    if held:
        record_held(root, "commit", *find_own_tool(environment))
    return held


def check_saved_note(event: dict[str, Any]) -> int:
    """
    Tell the agent what its own change to a note made worse.
    """
    saved = Path(event.get("tool_input", {}).get("file_path") or "")
    if not is_note(saved.name) or not saved.is_file():
        return 0
    try:
        root = find_root(saved.parent)
    except SetupError:
        return 0  # not in a git repo
    if not (root / CONFIG).is_file():
        return 0
    config = load_config(root)
    if not is_on(config, "on_save"):
        return 0
    path = find_place(saved).relative_to(root.resolve()).as_posix()
    now = {key: problem for key, problem in find_problems(notes_on_disk(root), config).items() if key[1] == path}
    now = explain_working_files(root, now, config)
    new, _ = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    if new:
        output = {
            "hookEventName": "PostToolUse",
            "additionalContext": "home-keeper: " + " ".join(new),
        }
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


def list_notes(root: Path) -> int:
    config = load_config_or_defaults(root)
    notes = without_ignored(notes_on_disk(root), config)
    links = find_links(notes)
    problems = find_problems(notes, config)
    days = last_changes(root)
    print("| Note | Words | Last changed | Links to it | Breaks |")
    print("| --- | --- | --- | --- | --- |")
    for path, text in sorted(notes.items()):
        broken = ", ".join(rule for rule, where in problems if where == path)
        day = days.get(path, "not committed")
        print(f"| {path} | {count_note(text)} | {day} | {len(find_sources(path, links))} | {broken} |")
    words = sum(count_note(text) for text in notes.values())
    print(f"\n{count_as(len(notes), 'note')}, {count_as(words, 'word')}")
    return 0
