"""
A file that is gone, or closed, when the sweep after a reply comes to read it.
"""

from __future__ import annotations

import shutil
import sys
from itertools import count

import pytest
from conftest import SCRIPT, Repo, read_answer
from programs import NEEDS_CLOSED_FILES
from stand_in import StandIn, find
from sweeps import Session, switch_on
from who_says_it import say

# Runs the script that comes after the first three arguments. The first one is the name of a file, and the second what
# goes, itself or its folder, right before the script opens the file for the so-many-th time.
GOES_WHEN_OPENED = """
import os, runpy, shutil, sys
name, goes, left = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.argv = sys.argv[4:]

def watch(event, given):
    global left
    if event == "open" and left and os.path.basename(str(given[0])) == name:
        left -= 1
        if not left:
            shutil.rmtree(goes) if os.path.isdir(goes) else os.unlink(goes)

sys.addaudithook(watch)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


@pytest.fixture
def session(repo: Repo, models: StandIn) -> Session:
    switch_on(repo)
    models.put_first(repo.env)
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel here.\n")
    repo.commit()
    return Session(repo, models)


def finish_while_it_goes(session: Session, path: str, goes: str, opening: int) -> None:
    """
    The agent has replied, and this goes right before the sweep opens the file for the so-many-th time.
    """
    program = [sys.executable, "-c", GOES_WHEN_OPENED, path.rpartition("/")[2], goes, str(opening), str(SCRIPT)]
    event = session.repo.describe("Stop", {"session_id": session.name, "prompt_id": "t1", "stop_hook_active": False})
    assert read_answer(session.repo.run(*program, "hook", stdin=event)) == {}


@pytest.mark.parametrize(
    ("path", "goes", "was_there"),
    [
        ("drafts/plan.md", "drafts", False),
        ("plan.md", "plan.md", True),
        ("AGENTS.md", "AGENTS.md", False),  # which is opened for its rules too
    ],
)
def test_a_file_that_goes_during_the_look_is_passed_over(
    session: Session, path: str, goes: str, was_there: bool
) -> None:
    say(session.repo, "fine file README.md")  # so that every new file is compared with it
    for opening in count(1):
        session.name = f"s{opening}"  # a new conversation, which sees the project as it is now
        script = f"fix_{opening}.py"
        session.models.behave(find(script), find(path, "copy", f"From the agent {opening}."))
        if was_there:
            session.repo.write(path, f"Mine {opening}.\n")
        session.ask()
        session.repo.write(path, f"Mine {opening}.\nFrom the agent {opening}.\n")
        session.repo.write(script, "import re\n")
        finish_while_it_goes(session, path, goes, opening)
        told = session.ask()
        assert f"{script} may be a leftover" in told
        assert "systemMessage" not in session.answer
        if (session.repo.path / path).exists():
            break  # it was opened less often than this
        assert path not in told
    assert opening > 2


@pytest.mark.parametrize("is_ignored", [True, False])
def test_what_went_before_the_look_is_passed_over(session: Session, is_ignored: bool) -> None:
    if is_ignored:
        session.repo.write(".gitignore", "drafts/\n")
        session.repo.commit()
    session.models.behave(find("fix_dates.py"))
    session.ask()
    session.write("drafts/plan.md", "From the agent.\n")
    session.write("fix_dates.py", "import re\n")
    shutil.rmtree(session.repo.path / "drafts")
    session.finish()
    assert "fix_dates.py may be a leftover" in session.ask()
    assert "systemMessage" not in session.answer


def test_a_file_that_went_and_came_back_is_read(session: Session) -> None:
    session.ask()
    session.repo.write("plan.md", "From the agent.\n")
    finish_while_it_goes(session, "plan.md", "plan.md", 1)
    session.ask()
    session.repo.write("plan.md", "Once more from the agent.\n")
    session.finish()
    (asked,) = session.read()
    assert "Once more from the agent." in asked


@NEEDS_CLOSED_FILES
def test_a_file_that_is_there_and_cant_be_read_is_named(session: Session) -> None:
    session.ask()
    session.repo.write("drafts/plan.md", "From the agent.\n")
    (session.repo.path / "drafts/plan.md").chmod(0)
    session.finish()
    told = session.ask()
    assert "What the last reply wrote wasn't read: " in told
    assert "Permission denied" in told
    assert "drafts/plan.md" in told
