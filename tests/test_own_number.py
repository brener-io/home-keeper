"""
The number of this version: in one place, and higher with each change to the script.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from conftest import ROOT, SCRIPT, Repo
from newer import VERSION_LINE, read_now


def ask_git(folder: Path, *args: str) -> str:
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    asked = ["git", "-c", f"core.excludesFile={os.devnull}", *args]  # not what the person tells Git to ignore
    done = subprocess.run(asked, cwd=folder, env=env, capture_output=True, encoding="utf-8", check=False)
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
        max(map(int, VERSION_LINE.findall(text)), default=0)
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
def test_a_changed_script_with_the_same_number_is_found(work: Repo, path: str) -> None:
    work.write("README.md", "Another text.\n")
    assert not find_forgotten_number(work.path)
    work.write(path, "x = 2\n")
    assert "higher than 4. It is 4." in find_forgotten_number(work.path)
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
    assert lines.count(f"VERSION = {read_now()}") == 1
    assert '\nversion = "0" ' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")  # which uv can't do without


def read_plugin_file(name: str) -> dict:
    return json.loads((ROOT / ".claude-plugin" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["plugin.json", "marketplace.json"])
def test_a_plugin_file_has_no_number_because_one_would_stop_updates(name: str) -> None:
    about = read_plugin_file(name)
    for part in (about, *about.get("plugins", [])):
        assert "version" not in part


def test_the_list_hides_nothing_that_the_plugin_says_about_itself() -> None:
    """
    What the list says wins over the plugin's own file, so an old text there would be the one that people see.
    """
    plugin = read_plugin_file("plugin.json")
    [entry] = read_plugin_file("marketplace.json")["plugins"]
    assert entry.keys() & plugin.keys() == {"name"}
    assert entry["name"] == plugin["name"] == "home-keeper"  # which people type
    assert entry["tags"] == plugin["keywords"]
