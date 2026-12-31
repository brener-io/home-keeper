"""
Which version the script has, and what it says about the copy in a project.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from before_the_split import COPY, install_the_single_file
from conftest import SCRIPT, Repo
from newer import install_from, install_the_one_before_versions, make_version, read_now
from programs import NEEDS_LINKS

A_MODULE = ".home-keeper/keeper/wording.py"
A_MODULE_IN_A_FOLDER = ".home-keeper/keeper/try_outs/view.py"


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
    assert ask(outside) == f"home-keeper, version {read_now()}\n"
    assert ask(bare_repo) == f"home-keeper, version {read_now()}\n"


def test_it_says_that_the_copy_is_older_with_both_versions(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    told = ask(bare_repo, make_version(bare_repo, 1012))
    assert told.startswith("home-keeper, version 1012\n")
    assert f"The copy in {bare_repo.path / '.home-keeper'} is older: version {read_now()}." in told


@pytest.mark.parametrize("install", [install_the_single_file, install_the_one_before_versions])
def test_a_copy_from_before_versions_is_older(bare_repo: Repo, install: Callable[[Repo], object]) -> None:
    install(bare_repo)
    assert "is older: from before there were versions." in ask(bare_repo)


def test_a_copy_can_be_the_same_or_newer(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    assert "has the same version." in ask(bare_repo)
    install_from(bare_repo, make_version(bare_repo, 1012))
    assert "is newer: version 1012." in ask(bare_repo)
    assert "is the one that was started." in ask(bare_repo, COPY)


def edit(repo: Repo) -> str:
    with (repo.path / A_MODULE).open("a", encoding="utf-8") as file:
        file.write("# mine\n")
    return A_MODULE


def edit_in_a_folder(repo: Repo) -> str:
    with (repo.path / A_MODULE_IN_A_FOLDER).open("a", encoding="utf-8") as file:
        file.write("# mine\n")
    return A_MODULE_IN_A_FOLDER


def edit_the_start_file(repo: Repo) -> str:
    with (repo.path / COPY).open("a", encoding="utf-8") as file:
        file.write("# mine\n")
    return COPY


def add(repo: Repo) -> str:
    repo.write(".home-keeper/keeper/mine.py", "x = 1\n")
    return ".home-keeper/keeper/mine.py"


def add_in_a_folder(repo: Repo) -> str:
    repo.write(".home-keeper/keeper/try_outs/mine.py", "x = 1\n")
    return ".home-keeper/keeper/try_outs/mine.py"


def spoil_the_list(repo: Repo) -> str:
    repo.write(".home-keeper/keeper/copied.json", "<<<<<<< HEAD\n")
    return ".home-keeper/keeper/copied.json"


def drop_the_list(repo: Repo) -> str:
    (repo.path / ".home-keeper/keeper/copied.json").unlink()
    return ".home-keeper/keeper/copied.json"


@pytest.mark.parametrize(
    "change",
    [edit, edit_in_a_folder, edit_the_start_file, add, add_in_a_folder, spoil_the_list, drop_the_list],
)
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
    bare_repo.write(".home-keeper/keeper/try_outs/__pycache__/view.cpython-39.pyc", "x")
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
    assert f"is older: version {read_now()}." in ask(bare_repo, start)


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
