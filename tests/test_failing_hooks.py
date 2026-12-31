"""
A hook that can't do its work says so to the person in one line, and nobody is held up.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from private_finds import ADDRESS, shop, tell  # noqa: F401
from programs import NEEDS_CLOSED_FILES
from who_says_it import say


def read_line(told: tuple[int, str, str]) -> str:
    """
    The one line for the person. An end other than 0 and a text as an error look like a broken hook in both tools.
    """
    code, said, error = told
    assert (code, error) == (0, "")
    line = json.loads(said)["systemMessage"]
    assert "\n" not in line
    return line


@pytest.fixture
def closed(shop: Repo, names: Path) -> Iterator[Repo]:  # noqa: F811
    """
    A project in which home-keeper can't write in its own folder.
    """
    shop.configure(
        mode="warn", rules={"names": True}, sweep={"after_reply": True}, review={"before_push": True}, handoff={}
    )
    tell(shop, "UserPromptSubmit", prompt="Go on")
    work = shop.path / ".home-keeper/work"
    folders = [work, *(place for place in work.rglob("*") if place.is_dir())]
    shop.write("docs/club.md", f"{ADDRESS}\n")
    for folder in folders:
        folder.chmod(0o500)
    yield shop
    for folder in folders:
        folder.chmod(0o700)


@NEEDS_CLOSED_FILES
@pytest.mark.parametrize("tool", ["claude", "codex"])
@pytest.mark.parametrize("event", ["UserPromptSubmit", "Stop"])
def test_a_folder_it_cant_write_in_is_told_in_one_line(closed: Repo, event: str, tool: str) -> None:
    line = read_line(tell(closed, event, prompt="Go on", tool=tool))
    assert line.startswith("home-keeper: ")
    assert "Permission denied" in line


@NEEDS_CLOSED_FILES
def test_what_the_person_said_is_still_answered(closed: Repo) -> None:
    said = say(closed, "fine 2 in repo")
    assert "Fine in repo from now on" in said["person"]
    assert "Permission denied" in said["person"]
    assert "Permission denied" in said["agent"]


@NEEDS_CLOSED_FILES
def test_a_private_name_is_still_turned_back(closed: Repo) -> None:
    command = "gh issue comment 3 -b 'Ask Blue Heron'"
    code, said, error = tell(closed, "PreToolUse", tool_input={"command": command})
    assert (code, error) == (0, "")
    assert json.loads(said)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("told", ["", "not json", "[]", "3", '{"hook_event_name": "Stop"'])
def test_an_event_that_cant_be_read_is_told_in_one_line(repo: Repo, told: str) -> None:
    done = repo.keeper("hook", stdin=told)
    line = read_line((done.returncode, done.stdout, done.stderr))
    assert "couldn't read what the tool told it" in line
    assert "Work goes on." in line


def test_settings_that_cant_be_read_are_not_told_as_a_handoff(repo: Repo) -> None:
    repo.configure(handoff={"pick_up": True})
    repo.write(".home-keeper/config.json", "{")
    done = repo.keeper("hook", stdin=repo.describe("SessionStart", {"session_id": "a1", "source": "startup"}))
    line = read_line((done.returncode, done.stdout, done.stderr))
    assert "nothing could be done for this session: the settings are not valid JSON" in line
    assert "handoff" not in line
