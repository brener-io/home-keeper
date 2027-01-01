"""
Sets a project up: a copy of home-keeper, its first settings, a line in the rules for agents and Git's hooks.
"""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path

from keeper.agent_hooks.git_hooks import (
    COMMIT_MSG_HOOK,
    HOOKS,
    PRE_COMMIT_HOOK,
    PRE_PUSH_HOOK,
    SAY_REFUSED,
    GitHook,
)
from keeper.agent_hooks.line_in_hook import put_line_in
from keeper.agent_hooks.own_file import explain_not_changeable, replace_whole
from keeper.copies.in_git import is_any_left_out_by_git, is_any_module_left_out
from keeper.copies.renew import put_copy
from keeper.errors import SetupError
from keeper.git import find_in_git_folder, find_root, find_shared_git_folder
from keeper.own_project import is_own_project, refuse_in_own_worktree
from keeper.settings import (
    CONFIG,
    DEFAULTS,
    HOME,
    LOADED_WITHOUT_A_LINK,
    MODULES,
    OWN_COMMAND,
    STARTER,
    is_review_on,
    load_config,
)
from keeper.try_out_place import refuse_in_try_out
from keeper.wording import count_note, join_words

# A project has only the script and not the guide, so this is a page on the web.
SWITCHES_PAGE = (
    "https://github.com/brener-io/home-keeper/blob/main/docs/guide/settings-and-commands.md#switch-a-part-on-yourself"
)

INTO_OWN_HOOKS = "--into-own-hooks"
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."


def find_rules(root: Path) -> Path:
    """
    The rules for agents that get the line, or would have.
    """
    return next((root / name for name in LOADED_WITHOUT_A_LINK if (root / name).is_file()), root / "AGENTS.md")


def ask_agents_to_keep_private_things_out(root: Path) -> list[str]:
    rules = find_rules(root)
    if add_keep_out(rules, root):
        return [f"Added a line to {rules}, asking agents to leave out private details. Read it before you commit."]
    return [f"I didn't change {rules.name}. Make sure it has this line:", f"  {KEEP_OUT}"]


def has_room_for_keep_out(name: str, text: str) -> bool:
    """
    Also False when the line is there already.
    """
    return KEEP_OUT not in text and count_note(f"{text} {KEEP_OUT}") <= DEFAULTS["limits"][name]


def add_keep_out(rules: Path, root: Path) -> bool:
    """
    Add the line, unless it is there already, it doesn't fit the limit or the file isn't this repo's to change.
    """
    if not rules.is_file() or root.resolve() not in rules.resolve().parents:
        return False
    text = rules.read_text(encoding="utf-8", errors="replace")
    end = "\r\n" if b"\r\n" in rules.read_bytes() else "\n"  # as the rest of the file, on every system
    if not has_room_for_keep_out(rules.name, text):
        return False
    try:
        with rules.open("a", encoding="utf-8", newline=end) as file:
            file.write(f"\n{KEEP_OUT}\n" if text.endswith("\n") else f"\n\n{KEEP_OUT}\n")
    except OSError:
        return False
    return True


def take_keep_out(text: str) -> str:
    """
    The rules without the line, and without the empty one that came with it. A line that somebody changed stays.
    """
    lines = text.splitlines(keepends=True)
    at = next((number for number, line in enumerate(lines) if line.rstrip("\r\n") == KEEP_OUT), None)
    if at is None:
        return text
    is_last = at + 1 == len(lines) or not lines[at + 1].strip()
    start = at - 1 if at and is_last and not lines[at - 1].strip() else at
    return "".join([*lines[:start], *lines[at + 1 :]])


def add_git_hook(root: Path, hook: GitHook, goes_into_own: bool) -> bool:
    """
    Whether it was left out of a hook that somebody else wrote, and could still go in after a yes.
    """
    name = hook.name
    path = find_in_git_folder(root, f"hooks/{name}")
    now = path.read_text(encoding="utf-8", errors="replace") if path.exists() else None
    # With "\r\n" too, because reading turns that into "\n". In home-keeper's own project every hook stays, even
    # an empty one: everybody at work there shares it, and somebody may have emptied it to switch the check off.
    may_replace = now in ("", *hook.scripts[1:]) and not is_own_project(root)
    if now is not None and not may_replace:
        if f"$python {HOME}/home_keeper.py {hook.command}" in now and SAY_REFUSED not in now:
            print(f"The {name} check is already in {path}")
            if is_ignored_by_git(path):
                explain_switched_off(path)
            return False
        return add_to_own_hook(root, path, hook, goes_into_own)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(hook.scripts[0].encode())  # as it is: sh stops at a "\r"
    path.chmod(0o755)
    print(f"{'Renewed' if now else 'Added'} the {name} check: {path}")
    return False


def add_to_own_hook(root: Path, path: Path, hook: GitHook, goes_into_own: bool) -> bool:
    before = path.read_bytes()
    added = put_line_in(before, hook)
    reason = added.reason or explain_own_hook_stays(root, path)
    is_off = is_ignored_by_git(path)
    if goes_into_own and not reason and not is_off:
        replace_whole(path, before, added.text)
        print(f"{added.said}: {path}")
        return False
    if added.is_older:
        does = "refuses a commit when it finds no Python" if SAY_REFUSED.encode() in before else "needs python3"
        print(f"The {hook.name} check is already in {path}, in an older form that {does}.")
    else:
        print(f"This repo already has a {hook.name} hook, so I left it alone: {path}")
    if reason:
        print(f"home-keeper can't put its line in there by itself, because {reason}.")
        print("This is the line. It goes in by hand, only after the person's yes to that file:")
        print(f"  {hook.lines[0]}")
    if is_off:
        explain_switched_off(path)
    return not reason and not is_off


def is_ignored_by_git(hook: Path) -> bool:
    """
    Git asks the system the same. Windows has no such mark: every file can run there, and Git runs each hook.
    """
    return not os.access(hook, os.X_OK)


def explain_switched_off(hook: Path) -> None:
    print("Git ignores that hook, because it isn't marked as executable: nothing in it runs, and no line in it would.")
    print("Somebody can have switched it off on purpose. After the person's yes, this switches on all that is in it:")
    print(f"  chmod +x {shlex.quote(str(hook))}")
    print("Then install again.")


def explain_own_hook_stays(root: Path, path: Path) -> str:
    """
    Nothing when a line can go in and 'uninstall' can take it out again.
    """
    if is_own_project(root):
        return "this is its own project, where everybody at work shares that hook"
    place = path.resolve()
    if find_shared_git_folder(root) not in place.parents:
        if root.resolve() not in place.parents:
            return "it isn't only this project's: other projects use it too, and would get the line"
        if is_any_left_out_by_git(root, [str(path)]):
            return "a hook manager makes that file, and the line belongs in the file of that manager that is in Git"
    return explain_not_changeable(path)


def explain_commit(root: Path) -> list[str]:
    starter, modules = f"{HOME}/{STARTER.name}", f"{HOME}/{MODULES.name}"
    said = [f"Commit both, because one doesn't work without the other: {starter} and the folder {modules}"]
    if is_any_module_left_out(root) and not is_any_left_out_by_git(root, [starter]):
        said.append(f"Git ignores that folder here, or a part of it. Add it with: git add --force {modules}")
    return said


def put_files(root: Path) -> list[str]:
    """
    The part of an install that stays inside this folder: the copy, the first settings and a line in the rules for
    agents. It touches no hook, and gives back what to tell the person.
    """
    copied = put_copy(root)
    said = [f"{copied.said} Settings: {root / CONFIG}"]
    if copied.is_new:
        said += explain_commit(root)
    if not (root / CONFIG).exists():
        (root / CONFIG).write_bytes(f"{json.dumps(DEFAULTS, indent=2)}\n".encode())
        said += ask_agents_to_keep_private_things_out(root)
    return said


def insist_on_names(into_own: list[str]) -> None:
    """
    A yes is for one hook, so each that gets a line is named.
    """
    possible = [hook.name for hook in HOOKS]
    if not into_own or not set(into_own) <= set(possible):
        raise SetupError(
            f"{INTO_OWN_HOOKS} needs the name of each hook that the person said yes to, out of"
            f" {join_words(possible)}. Nothing was changed."
        )


def tell_left_alone(left: list[str]) -> None:
    """
    The hooks that a line can still go in.
    """
    if not left:
        return
    print("The check can go in there as one line of its own, in the place of an older one if there is one.")
    print("'uninstall' takes out only that line.")
    more = ", for each hook apart. Leave out each one without a yes" if len(left) > 1 else ""
    print(f"Only after the person's yes{more}:")
    print(f"  {OWN_COMMAND} install . {INTO_OWN_HOOKS} {' '.join(left)}")


def install(folder: str, leaves_hooks: bool, into_own: list[str] | None) -> int:
    """
    With a list, home-keeper's line also goes into the hooks on it that somebody else wrote.
    """
    if into_own is not None:
        insist_on_names(into_own)
    named = into_own or []
    root = find_root(folder)
    refuse_in_own_worktree(root)
    if not leaves_hooks:
        refuse_in_try_out(root)
    print("\n".join(put_files(root)))
    if leaves_hooks:
        print(
            "No hook was added, in Git or for Claude Code and Codex. Installing again without that option adds Git's."
        )
        return 0
    hooks = [PRE_COMMIT_HOOK, COMMIT_MSG_HOOK, *([PRE_PUSH_HOOK] if is_review_on(load_config(root)) else [])]
    tell_left_alone([hook.name for hook in hooks if add_git_hook(root, hook, hook.name in named)])
    if PRE_PUSH_HOOK.name in named and PRE_PUSH_HOOK not in hooks:
        print(f"The {PRE_PUSH_HOOK.name} hook got no line, because review.before_push is off in {CONFIG}.")
    print(f"For what else can run by itself, see 'Switch a part on yourself' in home-keeper's guide: {SWITCHES_PAGE}")
    command = f"{OWN_COMMAND} hooks"
    print(f"Once its switch is on, {command} claude --write adds its hooks. For Codex: {command} codex --write")
    if not load_config(root)["setup"]["done"]:
        print(f"Agents: this was the first part of home-setup. Fill in {CONFIG} and add the hooks before you reply.")
    return 0
