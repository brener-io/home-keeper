"""
What a session gets back after it was shortened, where the agent saves by itself: only what it saved since the time
before.

A handoff is always saved now, so a shortening that comes after it stands some hours in the future.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from talks import CodexTalk, Talk, set_nothing


@pytest.fixture
def on(repo: Repo, tmp_path: Path) -> Repo:
    set_nothing(repo, tmp_path)
    repo.configure(handoff={"save_by_itself": True})
    repo.commit()
    return repo


@pytest.fixture(params=[Talk, CodexTalk], ids=["claude", "codex"])
def talk(on: Repo, request: pytest.FixtureRequest) -> Iterator[Talk]:
    opened = request.param(on)
    opened.window.start("s1")
    opened.answer(20_000)
    yield opened
    opened.window.close()


def test_an_older_handoff_is_only_named(talk: Talk) -> None:
    talk.window.save("The shed", "Next: paint the door.")
    assert talk.hear_of_shortening(hours=1).agent.startswith("Handoff: The shed\n")
    talk.answer(30_000)
    told = talk.hear_of_shortening(hours=2)
    assert "paint the door" not in told.agent
    named, offer = told.agent.split("\n\n")
    assert len(named.splitlines()) == 1
    assert '"The shed" of ' in named
    assert "handoff take s1" in named
    assert "offers a handoff" in offer
    assert told.person == ""
    assert "Next: paint the door." in talk.window.handoff("take", "s1").stdout


def test_what_was_saved_since_the_time_before_comes_back_each_time(talk: Talk) -> None:
    for hours in (-3, -2, -1):
        talk.window.save(f"Job {hours}")
        assert talk.hear_of_shortening(hours).agent.startswith(f"Handoff: Job {hours}\n")
        talk.answer(30_000)
    talk.window.save("The last job")
    assert talk.hear_of_shortening(hours=1).agent.startswith("Handoff: The last job\n")


def test_two_shortenings_with_nothing_in_between_count_as_one(talk: Talk) -> None:
    talk.window.save("The shed")
    for hours in (1, 2):
        assert talk.hear_of_shortening(hours).agent.startswith("Handoff: The shed\n")


def test_what_only_a_helper_said_in_between_does_not_count(on: Repo) -> None:
    talk = Talk(on)
    talk.answer(20_000)
    talk.window.save("The shed")
    for hours in (1, 2):
        assert talk.hear_of_shortening(hours).agent.startswith("Handoff: The shed\n")
        talk.answer(30_000, isSidechain=True)
    talk.window.close()


def test_each_session_gets_its_own(on: Repo, talk: Talk) -> None:
    talk.window.save("The shed")
    talk.shorten(hours=1)
    talk.answer(30_000)
    other = type(talk)(on, "other")
    other.window.start("s2")
    other.answer(20_000)
    other.window.save("The roof")
    assert other.hear_of_shortening(hours=2).agent.startswith("Handoff: The roof\n")
    assert '"The shed" of ' in (named := talk.hear_of_shortening(hours=2).agent)
    assert "The roof" not in named
    other.window.close()


def test_after_a_clear_the_new_session_gets_an_older_one_too(talk: Talk) -> None:
    talk.window.save("The shed")
    talk.shorten(hours=1)
    talk.answer(30_000)
    talk.hear_of_shortening(hours=2)
    assert talk.window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_with_only_the_old_switches_an_older_one_comes_back(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"pick_up": True, "remind": True})
    talk.window.save("The shed")
    for hours in (1, 2, 3):
        assert talk.hear_of_shortening(hours).agent.startswith("Handoff: The shed\n")
        talk.answer(30_000)


def test_nothing_is_named_when_the_session_never_saved_one(talk: Talk) -> None:
    told = talk.hear_of_shortening()
    assert told.person == ""
    assert len(told.agent.splitlines()) == 1
    assert "offers a handoff" in told.agent


@pytest.mark.parametrize("record", [None, "", '{"type":"another form"}\n', '{"type":"compacted"}\n', "no JSON\n"])
def test_it_is_only_named_when_nobody_can_tell_its_age(talk: Talk, record: str | None) -> None:
    talk.window.save("The shed", "Next: paint the door.")
    talk.record.unlink()
    if record is not None:
        talk.record.write_text(record, encoding="utf-8")
    told = talk.window.tell("SessionStart", source="compact", transcript_path=str(talk.record)).agent
    assert "nobody can tell" in told
    assert '"The shed" of ' in told
    assert "handoff take s1" in told
    assert "paint the door" not in told


def test_a_tool_that_names_no_record_gets_the_line_too(talk: Talk) -> None:
    """
    Codex may say that it has none.
    """
    talk.window.save("The shed")
    assert "nobody can tell" in talk.window.tell("SessionStart", source="compact", transcript_path=None).agent
