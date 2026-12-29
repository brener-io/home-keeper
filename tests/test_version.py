"""
Which version the script has, and what it says about the copy in a project.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from before_the_split import COPY, install_the_single_file
from conftest import ROOT, SCRIPT, Repo
from newer import NOW, install_from, install_the_one_before_versions, make_version
from programs import NEEDS_LINKS

A_MODULE = ".home-keeper/keeper/notes.py"


@pytest.fixture(autouse=True)
def without_skills(bare_repo: Repo) -> None:
    bare_repo.set_home(bare_repo.path.parent / "home")


def ask(repo: Repo, start: str | Path = SCRIPT) -> str:
    done = repo.run(sys.executable, str(start), "version")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def test_a_command_shows_the_version_also_outside_a_project(bare_repo: Repo) -> None:
    outside = Repo(bare_repo.path.parent)
    outside.env = bare_repo.env
    assert ask(outside) == f"home-keeper, version {NOW}\n"
    assert ask(bare_repo) == f"home-keeper, version {NOW}\n"


def test_it_says_that_the_copy_is_older_with_both_versions(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    told = ask(bare_repo, make_version(bare_repo, 12))
    assert told.startswith("home-keeper, version 12\n")
    assert f"The copy in {bare_repo.path / '.home-keeper'} is older: version {NOW}." in told


@pytest.mark.parametrize("install", [install_the_single_file, install_the_one_before_versions])
def test_a_copy_from_before_versions_is_older(bare_repo: Repo, install: Callable[[Repo], object]) -> None:
    install(bare_repo)
    assert "is older: from before there were versions." in ask(bare_repo)


def test_a_copy_can_be_the_same_or_newer(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    assert "has the same version." in ask(bare_repo)
    install_from(bare_repo, make_version(bare_repo, 12))
    assert "is newer: version 12." in ask(bare_repo)
    assert "is the one that was started." in ask(bare_repo, COPY)


def edit(repo: Repo) -> str:
    with (repo.path / A_MODULE).open("a", encoding="utf-8") as file:
        file.write("# mine\n")
    return A_MODULE


def edit_the_start_file(repo: Repo) -> str:
    with (repo.path / COPY).open("a", encoding="utf-8") as file:
        file.write("# mine\n")
    return COPY


def add(repo: Repo) -> str:
    repo.write(".home-keeper/keeper/mine.py", "x = 1\n")
    return ".home-keeper/keeper/mine.py"


def spoil_the_list(repo: Repo) -> str:
    repo.write(".home-keeper/keeper/copied.json", "<<<<<<< HEAD\n")
    return ".home-keeper/keeper/copied.json"


def drop_the_list(repo: Repo) -> str:
    (repo.path / ".home-keeper/keeper/copied.json").unlink()
    return ".home-keeper/keeper/copied.json"


@pytest.mark.parametrize("change", [edit, edit_the_start_file, add, spoil_the_list, drop_the_list])
def test_it_names_what_somebody_changed_in_the_copy(bare_repo: Repo, change: Callable[[Repo], str]) -> None:
    bare_repo.keeper("install", ".")
    path = change(bare_repo)
    for start in (SCRIPT, COPY, make_version(bare_repo)):
        assert f"Somebody changed it since it was put there: {path}." in ask(bare_repo, start)


def test_what_git_and_python_do_to_a_copy_is_no_change(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    for file in (bare_repo.path / ".home-keeper").rglob("*.*"):
        if file.is_file():
            file.write_bytes(file.read_bytes().replace(b"\n", b"\r\n"))
    bare_repo.write(".home-keeper/keeper/__pycache__/notes.cpython-39.pyc", "x")
    bare_repo.write(".home-keeper/.gitignore", "work\n")
    bare_repo.write(".home-keeper/mine.md", "mine\n")
    assert "has the same version." in ask(bare_repo)


def test_a_module_that_an_undo_in_git_left_behind_is_no_change(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.commit()
    start = make_version(bare_repo)
    (start.parent / "keeper/later.py").write_text("x = 1\n", encoding="utf-8")
    install_from(bare_repo, start)
    bare_repo.git("checkout", "--", ".")
    assert (bare_repo.path / ".home-keeper/keeper/later.py").exists()
    assert f"is older: version {NOW}." in ask(bare_repo, start)


@NEEDS_LINKS
def test_a_copy_that_is_a_link_is_named_as_one(bare_repo: Repo) -> None:
    (bare_repo.path / ".home-keeper").mkdir()
    (bare_repo.path / COPY).symlink_to(SCRIPT)
    assert f"{bare_repo.path / COPY} is a link to {SCRIPT}" in ask(bare_repo)


def test_it_reads_the_settings_and_says_what_is_wrong_with_them(repo: Repo) -> None:
    repo.configure(colour="blue")
    done = repo.keeper("version")
    assert done.returncode == 2
    assert "unknown setting colour" in done.stderr


# The number goes up with each change


def ask_git(folder: Path, *args: str) -> str:
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    done = subprocess.run(["git", *args], cwd=folder, env=env, capture_output=True, encoding="utf-8", check=False)
    assert done.returncode == 0, f"This needs origin/main and the whole history: {done.stderr}"
    return done.stdout.strip()


PARTS = ("skills/home-repair/home_keeper.py", "skills/home-repair/keeper")


def find_forgotten_number(folder: Path) -> str:
    """
    Compared with where this work left the main branch, and also when it isn't committed yet. The number has to be
    higher than the one on the main branch now, because two pull requests can take the same.
    """
    left = ask_git(folder, "merge-base", "origin/main", "HEAD")
    changed = ask_git(folder, "diff", "--name-only", left, "--", *PARTS)
    changed += ask_git(folder, "ls-files", "--others", "--exclude-standard", "--", *PARTS)
    now, there = (
        max(map(int, re.findall(r"^VERSION = (\d+)$", text, re.MULTILINE)), default=0)
        for text in (
            (folder / PARTS[0]).read_text(encoding="utf-8"),
            ask_git(folder, "show", f"origin/main:{PARTS[0]}"),
        )
    )
    if changed and now <= there:
        return f"The script changed, so VERSION in {PARTS[0]} has to be higher than {there}. It is {now}."
    return ""


def test_the_script_has_a_higher_number_than_the_main_branch_when_it_changed() -> None:
    assert not find_forgotten_number(ROOT)


@pytest.fixture
def work(bare_repo: Repo) -> Repo:
    """
    A branch of a project like this one, that left the main branch at version 4.
    """
    bare_repo.write(PARTS[0], '"""Starts."""\nVERSION = 4\n')
    bare_repo.write(f"{PARTS[1]}/notes.py", "x = 1\n")
    bare_repo.commit()
    bare_repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    bare_repo.git("switch", "-q", "-c", "work")
    return bare_repo


@pytest.mark.parametrize("path", [f"{PARTS[1]}/notes.py", f"{PARTS[1]}/jobs/later.py"])
@pytest.mark.parametrize("is_committed", [True, False])
def test_a_changed_script_with_the_same_number_is_found(work: Repo, path: str, is_committed: bool) -> None:
    work.write("README.md", "Another text.\n")
    assert not find_forgotten_number(work.path)
    work.write(path, "x = 2\n")
    if is_committed:
        work.commit()
    assert "higher than 4. It is 4." in find_forgotten_number(work.path)
    work.write(PARTS[0], '"""Starts."""\nVERSION = 5\n')
    assert not find_forgotten_number(work.path)


def test_a_number_that_the_main_branch_took_meanwhile_is_found(work: Repo) -> None:
    work.git("switch", "-q", "main")
    work.write(PARTS[0], '"""Starts."""\nVERSION = 5\n')
    work.commit()
    work.git("update-ref", "refs/remotes/origin/main", "HEAD")
    work.git("switch", "-q", "work")
    assert not find_forgotten_number(work.path)  # nothing changed here
    work.write(PARTS[0], '"""Starts it."""\nVERSION = 5\n')
    assert "higher than 5. It is 5." in find_forgotten_number(work.path)


def test_without_the_main_branch_it_fails(work: Repo) -> None:
    work.git("update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(AssertionError, match="needs origin/main"):
        find_forgotten_number(work.path)


def test_the_number_is_in_one_place() -> None:
    lines = SCRIPT.read_text(encoding="utf-8").splitlines()
    assert lines.count(f"VERSION = {NOW}") == 1
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert "version" not in plugin
    assert '\nversion = "0" ' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")  # which uv can't do without
