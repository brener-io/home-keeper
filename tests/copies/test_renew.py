"""
A copy in a project that a newer version takes the place of.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

import pytest
from before_the_split import COPY, install_the_single_file
from conftest import SCRIPT, Repo
from newer import (
    install_from,
    install_the_one_before_folders,
    install_the_one_before_versions,
    make_version,
    read_now,
    renew,
)
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS, wait_for

HOME = ".home-keeper"
MODULE = f"{HOME}/keeper/check.py"
NEXT = f"{HOME}/next"
TURN = f"{HOME}/work/renewing"


def install_this_one(repo: Repo) -> None:
    install_from(repo, SCRIPT)


OLDER = [install_the_single_file, install_the_one_before_versions, install_the_one_before_folders]
BEFORE = [*OLDER, install_this_one]
NAMED: dict[Callable[[Repo], object], str] = {
    install_the_one_before_folders: "version 14",
    install_this_one: f"version {read_now()}",
}


def read_copy(repo: Repo) -> dict[str, bytes]:
    """
    Without the work folder, which holds the lock.
    """
    home = repo.path / HOME
    files = {path.relative_to(home).as_posix(): path for path in home.rglob("*") if path.is_file()}
    return {name: path.read_bytes() for name, path in files.items() if not name.startswith("work/")}


def check_it_works(repo: Repo) -> None:
    repo.write("STATUS.md", "word " * 11)
    done = repo.run(sys.executable, COPY, "check")
    assert done.returncode == 1, done.stderr
    assert "STATUS.md is 11 words" in done.stdout


def is_from(repo: Repo, version: int) -> bool:
    """
    All of it, and nothing that waits.
    """
    start = f"VERSION = {version}\n".encode() in (repo.path / COPY).read_bytes()
    modules = (repo.path / HOME / "keeper").rglob("*.py")
    return start and all(f"# from version {version}\n".encode() in module.read_bytes() for module in modules)


# What it does


@pytest.mark.parametrize("install", BEFORE)
def test_an_older_copy_is_replaced_and_one_line_names_both_versions(
    repo: Repo, install: Callable[[Repo], object]
) -> None:
    install(repo)
    repo.write("AGENTS.md", "# Rules\n")
    repo.write(".claude/settings.json", "{}\n")
    others = [f"{HOME}/config.json", "AGENTS.md", ".claude/settings.json", ".git/hooks/pre-commit"]
    first = [(repo.path / path).read_bytes() for path in others]
    done = renew(repo, make_version(repo, 1012))
    assert (done.returncode, done.stderr) == (0, "")
    (line,) = done.stdout.splitlines()
    assert "is version 1012 now" in line
    assert NAMED.get(install, "from before there were versions") in line
    assert is_from(repo, 1012)
    assert not (repo.path / NEXT).exists()
    assert [(repo.path / path).read_bytes() for path in others] == first
    check_it_works(repo)
    assert renew(repo, make_version(repo, 1013)).returncode == 0  # and that one can be renewed again
    assert is_from(repo, 1013)


# What gets committed of it


@pytest.mark.parametrize("install", BEFORE[1:])
def test_a_commit_without_the_new_files_of_the_copy_says_what_to_add(
    repo: Repo, install: Callable[[Repo], object]
) -> None:
    install(repo)
    repo.write("code.txt", "one\n")
    repo.commit()
    newer = make_version(repo, 1012)
    (newer.parent / "keeper/brand_new").mkdir()
    (newer.parent / "keeper/brand_new/__init__.py").write_text("# from version 1012\n", encoding="utf-8")
    line = renew(repo, newer).stdout
    add = f"git add {HOME}/home_keeper.py {HOME}/keeper"
    assert f"`{add}`" in line

    half = repo.run("git", "commit", "-am", "work")
    assert half.returncode == 0, half.stderr
    assert "has only a part of home-keeper's own files" in half.stdout + half.stderr
    assert add in half.stdout + half.stderr

    repo.git(*add.split()[1:])
    whole = repo.run("git", "commit", "-m", "the rest")
    assert "only a part" not in whole.stdout + whole.stderr
    assert repo.run("git", "status", "--short", "--", f"{HOME}/keeper").stdout == ""


def renew_and_add(repo: Repo, ignored: str) -> str:
    """
    In a project that has this in its .gitignore. The new version has a folder more.
    """
    repo.write(".gitignore", f"{ignored}\n")
    install_this_one(repo)
    repo.commit()
    newer = make_version(repo, 1012)
    (newer.parent / "keeper/brand_new").mkdir()
    (newer.parent / "keeper/brand_new/__init__.py").write_text("# from version 1012\n", encoding="utf-8")
    line = renew(repo, newer).stdout
    add = line.partition("come along with: `")[2].partition("`")[0]
    if add:
        assert repo.run_line(add).returncode == 0
    return line


def test_a_new_folder_that_git_ignores_is_added_all_the_same(repo: Repo) -> None:
    assert "git add --force" in renew_and_add(repo, "brand_new/")
    done = repo.run("git", "commit", "-m", "all of it")
    assert "only a part" not in done.stdout + done.stderr
    assert f"{HOME}/keeper/brand_new/__init__.py" in repo.run("git", "ls-files").stdout


def test_a_list_that_git_ignores_is_not_missed(repo: Repo) -> None:
    """
    The copy works without it.
    """
    assert "--force" not in renew_and_add(repo, "*.json")
    done = repo.run("git", "commit", "-m", "all of it")
    assert (done.returncode, "only a part" in done.stdout + done.stderr) == (0, False)
    assert f"{HOME}/keeper/copied.json" not in repo.run("git", "ls-files").stdout


def test_a_copy_that_git_ignores_is_not_for_a_commit(repo: Repo) -> None:
    line = renew_and_add(repo, ".home-keeper/")
    assert "is version 1012 now" in line
    assert "commit" not in line


def test_the_new_start_file_without_its_list_is_only_a_part(repo: Repo) -> None:
    install_this_one(repo)
    repo.commit()
    newer = make_version(repo, 1012)
    (newer.parent / "keeper/oven.py").write_text("# from version 1012\n", encoding="utf-8")
    renew(repo, newer)
    repo.git("add", COPY, f"{HOME}/keeper/commands.py")
    done = repo.run("git", "commit", "-m", "work")
    assert (done.returncode, "only a part" in done.stdout + done.stderr) == (0, True)


@NEEDS_LINKS
def test_modules_that_are_a_link_are_whole(repo: Repo) -> None:
    install_this_one(repo)
    link_the_modules(repo)
    repo.git("add", "--all")
    done = repo.run("git", "commit", "-m", "work")
    assert (done.returncode, "only a part" in done.stdout + done.stderr) == (0, False)


def test_the_same_version_changes_nothing(repo: Repo) -> None:
    install_this_one(repo)
    first = read_copy(repo)
    done = renew(repo, SCRIPT)
    assert done.returncode == 0
    assert "has the same version" in done.stdout
    assert read_copy(repo) == first


@pytest.mark.parametrize("command", [["renew", "."], ["renew", ".", "--replace-changed"], ["install", "."]])
def test_a_newer_copy_is_never_replaced(repo: Repo, command: list[str]) -> None:
    install_from(repo, make_version(repo, 1012))
    repo.write(MODULE, "x = 1\n")
    first = read_copy(repo)
    done = repo.keeper(*command)
    assert done.returncode == 0
    assert "is newer: version 1012" in done.stdout
    assert read_copy(repo) == first


@pytest.mark.parametrize("command", [["renew", "."], ["renew", ".", "--replace-changed"], ["install", "."]])
def test_the_copy_that_was_started_is_left_alone(repo: Repo, command: list[str]) -> None:
    install_this_one(repo)
    first = read_copy(repo)
    done = repo.run(sys.executable, COPY, *command)
    assert done.returncode == 0
    assert "is the one that was started" in done.stdout
    assert read_copy(repo) == first


def link_the_start_file(repo: Repo) -> Path:
    (repo.path / COPY).unlink()
    (repo.path / COPY).symlink_to(SCRIPT)
    return repo.path / COPY


def link_the_modules(repo: Repo) -> Path:
    (repo.path / HOME / "keeper").rename(repo.path.parent / "keeper")
    (repo.path / HOME / "keeper").symlink_to(repo.path.parent / "keeper")
    return repo.path / HOME / "keeper"


def link_the_whole_folder(repo: Repo) -> Path:
    (repo.path / HOME).rename(repo.path.parent / "shared")
    (repo.path / HOME).symlink_to(repo.path.parent / "shared")
    return repo.path / HOME


@NEEDS_LINKS
@pytest.mark.parametrize("make_link", [link_the_start_file, link_the_modules, link_the_whole_folder])
@pytest.mark.parametrize("command", [["renew", "."], ["renew", ".", "--replace-changed"], ["install", "."]])
def test_a_link_is_left_alone(repo: Repo, make_link: Callable[[Repo], Path], command: list[str]) -> None:
    install_this_one(repo)
    link = make_link(repo)
    first = read_copy(repo)
    done = repo.run(sys.executable, str(make_version(repo)), *command)
    assert done.returncode == 0
    assert f"{link} is a link to " in done.stdout
    assert link.is_symlink()
    assert read_copy(repo) == first


@NEEDS_LINKS
def test_a_link_that_git_wrote_as_a_file_is_left_alone(repo: Repo) -> None:
    """
    As it does on Windows for somebody who may not make links.
    """
    (repo.path / COPY).symlink_to("../skills/home_keeper.py")
    repo.commit()
    repo.git("config", "core.symlinks", "false")
    (repo.path / COPY).unlink()
    repo.git("checkout", "--", COPY)
    assert not (repo.path / COPY).is_symlink()
    done = renew(repo, SCRIPT)
    assert done.returncode == 0
    assert "is a link in Git" in done.stdout
    assert (repo.path / COPY).read_text(encoding="utf-8") == "../skills/home_keeper.py"


def test_a_project_without_a_copy_gets_none(repo: Repo) -> None:
    done = renew(repo, SCRIPT)
    assert done.returncode == 2
    assert "no copy of home-keeper" in done.stderr
    assert not (repo.path / COPY).exists()


@pytest.mark.parametrize(
    "gone", ["keeper/check.py", "keeper/try_outs/view.py", "keeper/try_outs", "keeper", "home_keeper.py"]
)
def test_a_copy_that_lost_a_file_is_repaired(repo: Repo, gone: str) -> None:
    install_this_one(repo)
    first = read_copy(repo)
    (repo.path / HOME / gone).rename(repo.path.parent / "gone")
    done = renew(repo, SCRIPT)
    assert done.returncode == 0, done.stderr
    assert "Repaired" in done.stdout
    assert read_copy(repo) == first


# A copy that somebody changed


@pytest.mark.parametrize(("command", "code"), [("renew", 1), ("install", 0)])
def test_a_changed_copy_is_named_and_left(repo: Repo, command: str, code: int) -> None:
    """
    To renew it is all that `renew` was asked for. `install` did the rest of its work.
    """
    install_this_one(repo)
    repo.write(MODULE, "x = 1\n")
    first = read_copy(repo)
    done = repo.run(sys.executable, str(make_version(repo)), command, ".")
    assert (done.returncode, done.stderr) == (code, "")
    assert f"Somebody changed it since it was put there: {MODULE}." in done.stdout
    assert "--replace-changed" in done.stdout
    assert read_copy(repo) == first


def test_a_yes_to_exactly_that_replaces_it_and_what_git_does_not_have_can_come_back(repo: Repo) -> None:
    install_this_one(repo)
    repo.write(MODULE, "x = 'in Git'\n")
    repo.commit()
    repo.write(f"{HOME}/keeper/mine.py", "x = 'only here'\n")
    done = renew(repo, make_version(repo, 1012), "--replace-changed")
    assert done.returncode == 0, done.stderr
    assert is_from(repo, 1012)
    assert f"{HOME}/keeper/mine.py" in done.stdout
    assert MODULE not in done.stdout
    (number,) = (line.split(":")[0].strip() for line in repo.keeper("undo").stdout.splitlines() if "mine.py" in line)
    repo.keeper("undo", number, "--to", "mine.txt")
    assert (repo.path / "mine.txt").read_text(encoding="utf-8") == "x = 'only here'\n"


def test_the_yes_that_it_asks_for_also_works_in_a_folder_with_a_space(repo: Repo) -> None:
    install_this_one(repo)
    repo.write(MODULE, "x = 1\n")
    repo.path = repo.path.rename(repo.path.parent / "My Shop")
    start = make_version(repo, 1012)
    asked = renew(repo, start).stdout.rpartition(": renew ")[2]
    done = repo.run_line(f"'{sys.executable}' '{start}' renew {asked}")
    assert done.returncode == 0, done.stderr
    assert is_from(repo, 1012)


def test_nothing_is_replaced_when_no_copy_may_be_kept(repo: Repo) -> None:
    repo.configure(sweep={"keep_cleaned_days": 0})
    install_this_one(repo)
    repo.write(MODULE, "x = 1\n")
    first = read_copy(repo)
    done = renew(repo, make_version(repo), "--replace-changed")
    assert done.returncode == 2
    assert "Commit" in done.stderr
    assert read_copy(repo) == first


def test_what_somebody_changed_before_there_were_versions_can_come_back(repo: Repo) -> None:
    """
    Nobody can tell whether such a copy was changed, but Git knows what isn't committed.
    """
    install_the_one_before_versions(repo)
    repo.commit()
    repo.write(MODULE, "x = 'mine'\n")
    done = renew(repo, SCRIPT)
    assert done.returncode == 0, done.stderr
    assert MODULE in done.stdout
    assert MODULE in repo.keeper("undo").stdout


@pytest.mark.parametrize("staged", [False, True])
@pytest.mark.parametrize("name", ["mine.py", "letters.py"])
def test_a_file_that_somebody_added_before_there_were_versions_can_come_back(
    repo: Repo, name: str, staged: bool
) -> None:
    install_the_one_before_versions(repo)
    repo.commit()
    path = f"{HOME}/keeper/{name}"
    repo.write(path, "x = 1\n")
    if staged:
        repo.git("add", path)
    done = renew(repo, make_version(repo, 1012))
    assert done.returncode == 0, done.stderr
    assert path in done.stdout
    assert path in repo.run(sys.executable, COPY, "undo").stdout


def test_a_copy_from_before_versions_that_is_in_no_commit_keeps_only_what_is_not_ours(repo: Repo) -> None:
    install_the_one_before_versions(repo)
    repo.write(f"{HOME}/keeper/mine.py", "x = 1\n")
    done = renew(repo, make_version(repo, 1012))
    assert done.returncode == 0, done.stderr
    assert f"no copy of {HOME}/keeper/mine.py as" in done.stdout


# A copy that has modules in another place


def list_modules(folder: Path) -> set[str]:
    files = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if "__pycache__" not in path.parts}
    return files - {"copied.json"}


@pytest.mark.parametrize("install", OLDER)
def test_no_file_from_an_older_copy_is_left(repo: Repo, install: Callable[[Repo], object]) -> None:
    install(repo)
    repo.write(f"{HOME}/keeper/__pycache__/try_out.cpython-39.pyc", "x")
    assert renew(repo, SCRIPT).returncode == 0
    assert list_modules(repo.path / HOME / "keeper") == list_modules(SCRIPT.parent / "keeper")
    assert not (repo.path / HOME / "keeper/__pycache__").exists()


def test_a_change_in_a_file_that_has_another_place_now_is_named_and_kept(repo: Repo) -> None:
    install_the_one_before_folders(repo)
    path = f"{HOME}/keeper/try_out_view.py"
    repo.write(path, "x = 'mine'\n")
    first = read_copy(repo)
    done = renew(repo, SCRIPT)
    assert done.returncode == 1
    assert f"Somebody changed it since it was put there: {path}." in done.stdout
    assert read_copy(repo) == first
    done = renew(repo, SCRIPT, "--replace-changed")
    assert done.returncode == 0, done.stderr
    assert not (repo.path / path).exists()
    assert path in done.stdout
    repo.keeper("undo", "1", "--to", "mine.txt")
    assert (repo.path / "mine.txt").read_text(encoding="utf-8") == "x = 'mine'\n"


@pytest.mark.parametrize("install", OLDER)
def test_an_older_copy_works_when_an_undo_in_git_leaves_the_new_folders_behind(
    repo: Repo, install: Callable[[Repo], object]
) -> None:
    """
    Python takes a folder before a module of the same name, so no folder may have a name that an older module had.
    """
    install(repo)
    repo.commit()
    assert renew(repo, SCRIPT).returncode == 0
    repo.git("stash")
    assert (repo.path / HOME / "keeper/try_outs").exists()
    check_it_works(repo)


# When it can't be done


def check_the_old_one_stays(repo: Repo, start: Path, why: str) -> None:
    first = read_copy(repo)
    done = renew(repo, start)
    assert (done.returncode, done.stdout) == (2, "")
    (line,) = done.stderr.splitlines()
    assert why in line
    assert "The old one is as it was." in line
    assert read_copy(repo) == first


def test_a_new_copy_that_does_not_know_a_setting_does_not_take_the_place(repo: Repo) -> None:
    install_this_one(repo)
    repo.configure(colour="blue")
    check_the_old_one_stays(repo, make_version(repo), "unknown setting colour")


def test_a_new_copy_that_does_not_start_does_not_take_the_place(repo: Repo) -> None:
    """
    This version works in the skill's folder and not in a project, because it needs a file that isn't copied.
    """
    install_this_one(repo)
    start = make_version(repo)
    (start.parent / "keeper/model_use/more.txt").write_text("x", encoding="utf-8")
    with (start.parent / "keeper/model_use/cost.py").open("a", encoding="utf-8") as file:
        file.write("open(__file__.replace('cost.py', 'more.txt')).close()\n")
    check_the_old_one_stays(repo, start, "more.txt")
    check_it_works(repo)


def test_a_new_copy_that_breaks_when_a_session_starts_does_not_take_the_place(repo: Repo) -> None:
    """
    That is where a still newer one would come in, so it could never be put right by itself.
    """
    install_this_one(repo)
    start = make_version(repo)
    with (start.parent / "keeper/session_start.py").open("a", encoding="utf-8") as file:
        file.write("\n\ndef answer_start(event, environment):\n    raise KeyError('oven')\n")
    check_the_old_one_stays(repo, start, "KeyError: 'oven'")


def test_a_file_of_the_person_in_the_waiting_place_stays(repo: Repo) -> None:
    install_this_one(repo)
    repo.write(f"{NEXT}/ideas.md", "Bread\n")
    assert renew(repo, SCRIPT).returncode == 0  # the same version
    check_the_old_one_stays(repo, make_version(repo), "ideas.md")
    assert (repo.path / NEXT / "ideas.md").read_text(encoding="utf-8") == "Bread\n"


@NEEDS_CLOSED_FILES
def test_in_a_folder_that_is_closed_the_old_copy_stays(repo: Repo) -> None:
    install_this_one(repo)
    start = make_version(repo)
    home = repo.path / HOME
    home.chmod(0o555)
    try:
        check_the_old_one_stays(repo, start, "Permission denied")
    finally:
        home.chmod(0o755)
    check_it_works(repo)


@NEEDS_CLOSED_FILES
def test_a_version_that_cannot_be_read_leaves_the_old_copy(repo: Repo) -> None:
    install_this_one(repo)
    start = make_version(repo)
    (start.parent / "keeper/later.py").touch(0o000)
    check_the_old_one_stays(repo, start, "Permission denied")


# Stopped halfway

# Stops the script right before one of its renames: as a person does with Ctrl-C, or at once, as a tool does at its
# time limit.
STOPPED = """
import os, pathlib, runpy, sys
step, how = int(sys.argv[1]), sys.argv[2]
sys.argv = sys.argv[3:]
steps = []

def stop_at(does):
    def rename(*args):
        if "keeper" in str(args[1]) or "next" in str(args[1]):  # and not a file in the work folder
            steps.append(does)
        if len(steps) == step:
            if how == "killed":
                os._exit(9)
            raise KeyboardInterrupt
        return does(*args)
    return rename

pathlib.Path.rename = stop_at(pathlib.Path.rename)
pathlib.Path.replace = stop_at(pathlib.Path.replace)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def renew_and_stop(repo: Repo, start: Path, step: int, how: str) -> None:
    done = repo.run(sys.executable, "-c", STOPPED, str(step), how, str(start), "renew", ".")
    assert done.returncode != 0, "It has fewer steps than this test thinks"
    assert how == "killed" or "KeyboardInterrupt" in done.stderr


STEPS = [
    (install, step) for install in BEFORE for step in ((1, 2) if install == install_the_single_file else (1, 2, 3))
]


@pytest.mark.parametrize(("install", "step"), STEPS)
def test_a_person_who_stops_it_has_the_copy_that_was_there(
    repo: Repo, install: Callable[[Repo], object], step: int
) -> None:
    install(repo)
    first = read_copy(repo)
    renew_and_stop(repo, make_version(repo), step, "stopped")
    assert read_copy(repo) == first
    check_it_works(repo)


@pytest.mark.parametrize(("install", "step"), STEPS)
def test_killed_at_any_step_the_copy_works_and_the_next_time_finishes_it(
    repo: Repo, install: Callable[[Repo], object], step: int
) -> None:
    install(repo)
    repo.commit()
    renew_and_stop(repo, make_version(repo, 1012), step, "killed")
    check_it_works(repo)
    done = repo.run("git", "commit", "-q", "--allow-empty", "-m", "x")
    assert "wasn't checked" not in done.stdout + done.stderr
    assert "next/" not in repo.run("git", "status", "--porcelain", "--untracked-files=all").stdout
    for version in (1012, 1013):  # the same one, and one that came meanwhile
        done = renew(repo, make_version(repo, version))
        assert done.returncode == 0, done.stderr
        assert "Somebody changed" not in done.stdout
        assert is_from(repo, version)
        assert not (repo.path / NEXT).exists()


@pytest.mark.parametrize(("install", "step"), STEPS)
def test_killed_at_any_step_a_later_version_finishes_it(
    repo: Repo, install: Callable[[Repo], object], step: int
) -> None:
    install(repo)
    renew_and_stop(repo, make_version(repo, 1012), step, "killed")
    done = renew(repo, make_version(repo, 1013))
    assert done.returncode == 0, done.stderr
    assert is_from(repo, 1013)


def test_one_that_was_stopped_late_is_told_as_the_renewal_that_it_was(repo: Repo) -> None:
    install_this_one(repo)
    start = make_version(repo, 1012)
    renew_and_stop(repo, start, 3, "killed")
    line = renew(repo, start).stdout
    assert f"is version 1012 now. It was version {read_now()}." in line
    assert "stopped halfway" in line
    assert "there to commit" in line
    assert "has the same version" in renew(repo, start).stdout


@pytest.mark.parametrize("step", [1, 2, 3])
def test_until_it_is_finished_the_copy_says_the_version_that_runs(repo: Repo, step: int) -> None:
    """
    So that whoever compares it with the skills sees that there is still something to do.
    """
    install_this_one(repo)
    renew_and_stop(repo, make_version(repo, 1012), step, "killed")
    told = repo.run(sys.executable, COPY, "version").stdout
    assert told.startswith(f"home-keeper, version {1012 if step == 3 else read_now()}\n")


@pytest.mark.parametrize("step", [1, 2])
def test_a_first_copy_that_is_killed_can_be_made_again(repo: Repo, step: int) -> None:
    done = repo.run(sys.executable, "-c", STOPPED, str(step), "killed", str(SCRIPT), "install", ".")
    assert done.returncode != 0
    install_this_one(repo)
    check_it_works(repo)
    assert not (repo.path / NEXT).exists()


# Another program at the same moment

# Waits, in the middle of loading its modules, until the test goes on.
PAUSED = """
import pathlib, runpy, sys, time
here, go = map(pathlib.Path, sys.argv[1:3])
sys.argv = sys.argv[3:]

class Pause:
    def find_spec(self, name, path=None, target=None):
        if name == "keeper.note_files.rules" and not here.exists():
            here.touch()
            until = time.monotonic() + 60
            while not go.exists() and time.monotonic() < until:
                time.sleep(0.01)

sys.meta_path.insert(0, Pause())
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def start_beside(repo: Repo, *command: str) -> subprocess.Popen[str]:
    """
    A program that goes on while the test does something else.
    """
    pipe = subprocess.PIPE
    return subprocess.Popen(
        [sys.executable, *command], cwd=repo.path, env=repo.env, encoding="utf-8", stdout=pipe, stderr=pipe
    )


@contextmanager
def check_in_the_middle(repo: Repo) -> Generator[Path]:
    """
    Gives a newer version, for the test to put in while a check of the older one loads its modules. That check has to
    finish. In the newer one a function that note_files/rules.py has goes by another name, so no old module goes with a
    new one.
    """
    install_this_one(repo)
    repo.write("STATUS.md", "word " * 11)
    start, renamed = make_version(repo), set()
    for module in (start.parent / "keeper").rglob("*.py"):
        code, times = re.subn(r"\bfind_problems\b", "in_another_way", module.read_text(encoding="utf-8"))
        module.write_text(code, encoding="utf-8")
        renamed |= {module.stem} if times else set()
    assert {"rules", "check"} <= renamed
    here, go = repo.path.parent / "here", repo.path.parent / "go"
    with start_beside(repo, "-c", PAUSED, str(here), str(go), COPY, "check") as checking:
        wait_for(here)
        yield start
        go.touch()
        told, wrong = checking.communicate(timeout=60)
    assert wrong == ""
    assert "STATUS.md is 11 words" in told


def test_a_check_that_is_starting_during_a_whole_renewal_finishes(repo: Repo) -> None:
    with check_in_the_middle(repo) as start:
        assert renew(repo, start).returncode == 0


def test_a_check_that_is_starting_between_the_old_and_the_new_modules_finishes(repo: Repo) -> None:
    with check_in_the_middle(repo) as start:
        renew_and_stop(repo, start, 3, "killed")


def test_two_that_renew_at_once_do_it_once(repo: Repo) -> None:
    install_this_one(repo)
    start = str(make_version(repo, 1012))
    both = [start_beside(repo, start, "renew", ".") for _ in range(2)]
    told = sorted((one.communicate(timeout=60)[0] for one in both), key=lambda text: "now" in text)
    assert [one.returncode for one in both] == [0, 0]
    assert "has the same version" in told[0]
    assert "is version 1012 now" in told[1]
    assert is_from(repo, 1012)


# Says that another program has the turn, right before it waits for it.
WAITING = """
import fcntl, pathlib, runpy, sys
here, turn = pathlib.Path(sys.argv[1]), fcntl.flock
sys.argv = sys.argv[2:]

def wait(file, how):
    try:
        turn(file, how | fcntl.LOCK_NB)
    except BlockingIOError:
        if how & fcntl.LOCK_NB:
            raise
        here.touch()
        turn(file, how)

fcntl.flock = wait
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def hold(turn: TextIO) -> None:
    fcntl = pytest.importorskip("fcntl", reason="Windows doesn't delete a folder with a file that is open")
    fcntl.flock(turn, fcntl.LOCK_EX)


@contextmanager
def renew_that_waits(repo: Repo) -> Generator[tuple[subprocess.Popen[str], TextIO]]:
    """
    With the file of the turn that it waits for. It gets that when the file is closed. When it has to wait again, it
    makes the sign "here" again.
    """
    install_this_one(repo)
    start, here = str(make_version(repo, 1012)), repo.path.parent / "here"
    with (repo.path / TURN).open("a") as turn:
        hold(turn)
        with start_beside(repo, "-c", WAITING, str(here), start, "renew", ".") as waiting:
            try:
                wait_for(here)
                here.unlink()
                yield waiting, turn
            finally:
                turn.close()  # or a test that fails would wait here for ever


def test_one_that_waited_brings_back_no_copy_that_was_deleted_meanwhile(repo: Repo) -> None:
    with renew_that_waits(repo) as (waiting, turn):
        shutil.rmtree(repo.path / HOME)
        turn.close()
        _, wrong = waiting.communicate(timeout=60)
    assert waiting.returncode == 2
    assert "taken out" in wrong
    assert not (repo.path / HOME).exists()


def test_a_copy_that_is_taken_out_while_another_waits_stays_out(repo: Repo) -> None:
    with renew_that_waits(repo) as (waiting, turn):
        uninstall, here = ("uninstall", "--apply", "--lose-changes"), repo.path.parent / "leaving"
        with start_beside(repo, "-c", WAITING, str(here), str(SCRIPT), *uninstall) as leaving:
            wait_for(here)
            turn.close()
            assert leaving.wait(timeout=60) == 0
        waiting.communicate(timeout=60)
    assert not (repo.path / HOME).exists()


def test_one_that_waited_waits_again_when_the_copy_was_installed_again_meanwhile(repo: Repo) -> None:
    with renew_that_waits(repo) as (waiting, turn):
        shutil.rmtree(repo.path / HOME)
        install_this_one(repo)
        with (repo.path / TURN).open("a") as new_turn:
            hold(new_turn)
            turn.close()
            wait_for(repo.path.parent / "here")
        assert waiting.wait(timeout=60) == 0
    assert is_from(repo, 1012)


# What comes with it


def test_what_a_new_version_can_do_is_off_until_somebody_switches_it_on(bare_repo: Repo) -> None:
    """
    A setting that the project's file doesn't have counts as it is here. The first three are from the beginning, and
    the last one only tells what is new.
    """
    bare_repo.keeper("install", ".")
    settings = json.loads((bare_repo.path / HOME / "config.json").read_text(encoding="utf-8"))
    on = [f"{group}.{name}" for group, all_of_it in settings.items() if isinstance(all_of_it, dict)
          for name, value in all_of_it.items() if value is True]  # fmt: skip
    assert on == ["rules.on_save", "rules.on_commit", "setup.notice_skills", "setup.notice_new"]


def test_the_copy_is_renewed_in_the_worktree_that_was_named(repo: Repo) -> None:
    install_this_one(repo)
    repo.commit()
    repo.git("worktree", "add", "-q", "../tree", "-b", "side")
    done = repo.run(sys.executable, str(make_version(repo, 1012)), "renew", os.path.join("..", "tree"))
    assert done.returncode == 0, done.stderr
    tree = Repo(repo.path.parent / "tree")
    assert is_from(tree, 1012)
    assert not is_from(repo, 1012)
