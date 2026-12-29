"""
How the tests are run, and what must hold for the script's own file and the links to it.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from conftest import MODULES, ROOT, SCRIPT

CODE = [SCRIPT, *sorted(MODULES.rglob("*.py"))]


def list_tests(*args: str) -> list[str]:
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_list.py", *args]
    done = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", check=True)
    return [line for line in done.stdout.splitlines() if "::" in line]


def test_the_parts_are_all_the_tests_together() -> None:
    parts = [list_tests("--part", f"{number}/3") for number in (1, 2, 3)]
    assert all(parts)
    assert sorted(parts[0] + parts[1] + parts[2]) == sorted(list_tests())


@pytest.mark.parametrize("link", ["home_keeper.py", ".home-keeper/home_keeper.py"])
def test_the_script_is_there_once_and_the_others_are_links(link: str) -> None:
    kept = subprocess.run(["git", "ls-files", "-s", link], cwd=ROOT, capture_output=True, encoding="utf-8", check=True)
    assert kept.stdout.startswith("120000 ")
    there = ROOT / link
    if there.is_symlink():  # Git writes a text file with the path where it can't make links
        assert there.resolve() == SCRIPT
    else:
        assert (there.parent / there.read_text(encoding="utf-8")).resolve() == SCRIPT


def test_the_modules_are_there_once() -> None:
    kept = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, encoding="utf-8", check=True)
    folders = [path for path in kept.stdout.splitlines() if path.endswith("keeper/__init__.py")]
    assert folders == ["skills/home-repair/keeper/__init__.py"]


def test_the_modules_are_found() -> None:
    """
    Or the tests that read their code would pass on nothing.
    """
    assert {"home_keeper.py", "everything.py"} <= {file.name for file in CODE}


@pytest.mark.parametrize("file", CODE, ids=lambda file: file.name)
def test_no_name_in_a_module_is_given_twice(file: Path) -> None:
    """
    The later one would win everywhere, and neither ruff nor pyrefly says anything about it.
    """
    parts = ast.parse(file.read_text(encoding="utf-8")).body
    names = [getattr(part, "name", "") or ast.unparse(getattr(part, "target", part)).split(" = ")[0] for part in parts]
    assert [name for name, count in Counter(names).items() if count > 1] == []
