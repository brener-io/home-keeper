"""
How the tests are run, and the links that this repo keeps to its own script.
"""

from __future__ import annotations

import subprocess
import sys

import pytest
from conftest import ROOT, SCRIPT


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
