"""
Tests for a Git hook that somebody wrote before home-keeper came, and how the check gets into it without any pasting.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from conftest import Repo
from newer import install_from_history
from programs import NEEDS_LINKS, NEEDS_MARK

OWN = "#!/bin/sh\necho mine\n"
OLDER_LINE = "python3 .home-keeper/home_keeper.py check --staged || exit 1"
TOO_LONG = "word " * 2000
YES = ("--into-own-hooks", "pre-commit")
REFUSING = "0484175"  # the last commit whose hooks refused a commit without Python


def write_hook(repo: Repo, text: str = OWN, name: str = "pre-commit") -> Path:
    hook = repo.path / ".git/hooks" / name
    hook.write_bytes(text.encode())
    hook.chmod(0o755)
    return hook


def install(repo: Repo, *more: str) -> str:
    done = repo.keeper("install", ".", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def find_longest_line(repo: Repo, said: str) -> int:
    """
    Without the place of the project: a temporary folder on a Mac has a name of more than 100 letters.
    """
    short = said.replace(str(repo.path.resolve()), "my-shop").replace(str(repo.path), "my-shop")
    return max(len(line) for line in short.splitlines() if "github.com" not in line)


def test_without_a_yes_it_stays_and_a_short_command_is_shown(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo)
    said = install(bare_repo)
    assert hook.read_bytes() == OWN.encode()
    assert "already has a pre-commit hook" in said
    assert said.count("python3 .home-keeper/home_keeper.py install . --into-own-hooks pre-commit\n") == 1
    assert "check --staged" not in said
    assert find_longest_line(bare_repo, said) < 250


def test_after_a_yes_the_check_goes_in_as_one_line_and_the_rest_still_runs(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo)
    said = install(bare_repo, *YES)
    first, line, rest = hook.read_text(encoding="utf-8").split("\n", 2)
    assert (first, rest) == ("#!/bin/sh", "echo mine\n")
    assert "home_keeper.py check --staged" in line
    assert f"Added the pre-commit check to the hook that was there, as its second line: {hook}" in said
    assert find_longest_line(bare_repo, said) < 250
    bare_repo.configure()
    good = bare_repo.try_commit()
    assert good.returncode == 0
    assert "mine" in good.stdout + good.stderr
    bare_repo.write("STATUS.md", TOO_LONG)
    assert bare_repo.try_commit().returncode == 1


def test_a_yes_to_one_hook_is_no_yes_to_another_one(bare_repo: Repo) -> None:
    first, other = write_hook(bare_repo), write_hook(bare_repo, name="commit-msg")
    said = install(bare_repo)
    assert "install . --into-own-hooks pre-commit commit-msg\n" in said
    assert "Leave out each one without a yes" in said
    said = install(bare_repo, *YES)
    assert "home_keeper.py check --staged" in first.read_text(encoding="utf-8")
    assert other.read_bytes() == OWN.encode()
    assert "install . --into-own-hooks commit-msg\n" in said
    assert "Leave out" not in said


@pytest.mark.parametrize("names", [(), ("pre-comit",), ("pre-commit", "post-merge")])
def test_without_the_name_of_a_hook_it_is_refused_with_the_names_that_are_possible(
    bare_repo: Repo, names: tuple[str, ...]
) -> None:
    hook = write_hook(bare_repo)
    done = bare_repo.keeper("install", ".", "--into-own-hooks", *names)
    assert (done.returncode, done.stdout) == (2, "")
    assert "pre-commit, commit-msg and pre-push" in done.stderr
    assert hook.read_bytes() == OWN.encode()
    assert not (bare_repo.path / ".home-keeper").exists()


def test_a_yes_to_the_hook_for_a_push_says_when_its_switch_is_off(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo, name="pre-push")
    said = install(bare_repo, "--into-own-hooks", "pre-push")
    assert hook.read_bytes() == OWN.encode()
    assert "The pre-push hook got no line, because review.before_push is off" in said


@NEEDS_MARK
def test_a_hook_that_git_ignores_stays_and_the_person_hears_how_to_switch_it_on(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo)
    hook.chmod(0o644)
    said = install(bare_repo, *YES)
    assert hook.read_bytes() == OWN.encode()
    assert not os.access(hook, os.X_OK)
    assert "Git ignores that hook" in said
    assert "--into-own-hooks" not in said
    command = next(line for line in said.splitlines() if line.startswith("  chmod +x "))
    subprocess.run(command, shell=True, check=True)  # noqa: S602  what the person would type
    assert "Git ignores" not in install(bare_repo, *YES)
    bare_repo.configure()
    bare_repo.write("STATUS.md", TOO_LONG)
    assert bare_repo.try_commit().returncode == 1


@NEEDS_MARK
def test_a_hook_that_has_the_line_and_is_switched_off_since_is_no_check(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo)
    install(bare_repo, *YES)
    hook.chmod(0o644)
    said = install(bare_repo)
    assert "The pre-commit check is already in" in said
    assert "Git ignores that hook" in said
    assert not os.access(hook, os.X_OK)


def test_a_second_time_changes_nothing(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo)
    install(bare_repo, *YES)
    now = hook.read_bytes()
    said = install(bare_repo, *YES)
    assert hook.read_bytes() == now
    assert "The pre-commit check is already in" in said
    assert "--into-own-hooks" not in said


def test_uninstall_gives_the_hook_back_as_it_was(bare_repo: Repo) -> None:
    own = "#!/bin/sh\necho caf\u00e9\r\nnpm test"  # two kinds of line ends, and none at the end
    hook = write_hook(bare_repo, own)
    install(bare_repo, *YES)
    assert hook.read_bytes() != own.encode()
    assert bare_repo.keeper("uninstall", "--apply", "--lose-changes").returncode == 0
    assert hook.read_bytes() == own.encode()


def test_a_hook_without_a_first_line_for_the_shell_gets_it_at_the_top(bare_repo: Repo) -> None:
    hook = write_hook(bare_repo, "echo mine\n")
    said = install(bare_repo, *YES)
    line, rest = hook.read_text(encoding="utf-8").split("\n", 1)
    assert "home_keeper.py check --staged" in line
    assert rest == "echo mine\n"
    assert "as its first line" in said


def test_an_older_line_is_replaced_only_after_a_yes(bare_repo: Repo) -> None:
    older = f"#!/bin/sh\necho first\n{OLDER_LINE}\nnpm test\n"
    hook = write_hook(bare_repo, older)
    said = install(bare_repo)
    assert hook.read_text(encoding="utf-8") == older
    assert "in an older form that needs python3" in said
    assert "--into-own-hooks" in said
    said = install(bare_repo, *YES)
    lines = hook.read_text(encoding="utf-8").splitlines()
    assert [lines[0], lines[1], lines[3]] == ["#!/bin/sh", "echo first", "npm test"]
    assert "py -3" in lines[2]
    assert len(lines) == 4
    assert "Renewed the pre-commit check" in said


@pytest.mark.parametrize("name", ["pre-commit", "commit-msg"])
def test_an_older_line_that_refuses_a_commit_without_python_is_replaced_only_after_a_yes(
    bare_repo: Repo, name: str
) -> None:
    hook = write_hook(bare_repo, OWN, name)
    printed = install_from_history(bare_repo, REFUSING).splitlines()
    refusing = next(line.strip() for line in printed if "this commit is refused" in line)
    older = f"#!/bin/sh\necho first\n{refusing}\nnpm test\n"
    write_hook(bare_repo, older, name)
    said = install(bare_repo)
    assert hook.read_text(encoding="utf-8") == older
    assert "in an older form that refuses a commit when it finds no Python" in said
    assert f"install . --into-own-hooks {name}\n" in said
    said = install(bare_repo, "--into-own-hooks", name)
    lines = hook.read_text(encoding="utf-8").splitlines()
    assert [*lines[:2], *lines[3:]] == ["#!/bin/sh", "echo first", "npm test"]
    assert "this commit wasn't checked" in lines[2]
    assert f"Renewed the {name} check" in said
    assert "--into-own-hooks" not in install(bare_repo)


def test_an_older_hook_that_somebody_added_to_is_named_as_older_too(bare_repo: Repo) -> None:
    install_from_history(bare_repo, REFUSING)
    hook = bare_repo.path / ".git/hooks/pre-commit"
    own = f"{hook.read_text(encoding='utf-8')}echo mine\n"
    hook.write_text(own, encoding="utf-8")
    said = install(bare_repo, *YES)
    assert hook.read_text(encoding="utf-8") == own
    assert "in an older form that refuses a commit when it finds no Python" in said
    assert "somebody changed home-keeper's line" in said


@pytest.mark.parametrize(
    ("own", "reason"),
    [
        ("#!/usr/bin/env python3\nprint('mine')\n", "it isn't a shell script"),
        ("#!/bin/sh\n\0\n", "it isn't a shell script"),
        (f"#!/bin/sh\n{OLDER_LINE} # ours\n", "somebody changed home-keeper's line"),
    ],
    ids=["another language", "no text", "changed by somebody"],
)
def test_where_it_can_not_go_in_by_itself_it_says_why_and_shows_the_line(
    bare_repo: Repo, own: str, reason: str
) -> None:
    hook = write_hook(bare_repo, own)
    for more in ((), YES):
        said = install(bare_repo, *more)
        assert hook.read_bytes() == own.encode()
        assert reason in said
        assert "home_keeper.py check --staged; done" in said
        assert "only after the person's yes to that file" in said
        assert "--into-own-hooks" not in said


def test_what_a_hook_manager_makes_again_and_again_stays(bare_repo: Repo) -> None:
    """
    Husky writes these files itself, and keeps them out of Git. The line belongs in the file that the project keeps.
    """
    bare_repo.git("config", "core.hooksPath", ".husky/_")
    bare_repo.write(".husky/_/.gitignore", "*")
    bare_repo.write(".husky/_/pre-commit", OWN)
    said = install(bare_repo, *YES)
    assert (bare_repo.path / ".husky/_/pre-commit").read_text(encoding="utf-8") == OWN
    assert "a hook manager makes that file" in said
    assert "home_keeper.py check --staged; done" in said


def test_a_hook_that_other_projects_use_too_stays(bare_repo: Repo) -> None:
    shared = bare_repo.path.parent / "everybody"
    shared.mkdir()
    (shared / "pre-commit").write_text(OWN, encoding="utf-8")
    bare_repo.git("config", "core.hooksPath", str(shared))
    said = install(bare_repo, *YES)
    assert (shared / "pre-commit").read_text(encoding="utf-8") == OWN
    assert "other projects use it too" in said
    assert "only after the person's yes to that file" in said


@NEEDS_LINKS
def test_a_link_stays_a_link(bare_repo: Repo) -> None:
    bare_repo.write("tools/hook.sh", OWN)
    (bare_repo.path / ".git/hooks/pre-commit").symlink_to("../../tools/hook.sh")
    said = install(bare_repo, *YES)
    assert (bare_repo.path / "tools/hook.sh").read_text(encoding="utf-8") == OWN
    assert "it is no ordinary file" in said


def test_the_two_options_about_hooks_do_not_go_together(bare_repo: Repo) -> None:
    done = bare_repo.keeper("install", ".", "--without-hooks", *YES)
    assert done.returncode == 2
    assert not (bare_repo.path / ".home-keeper").exists()
