"""
A handoff that the agent saves without being asked: at the end of a reply, past the point of the reminder.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES
from talks import SKILL, CodexTalk, Talk, set_nothing
from windows import NOTHING, add_worktree, refuse_to_write

SWITCH = {"save_by_itself": True}
RUN_BY_A_PROGRAM = {"claude": {"CLAUDE_CODE_EXECPATH": "/bin/claude"}, "codex": {"CODEX_THREAD_ID": "s0"}}


def end(talk: Talk, by_a_program: bool = False, **more: object) -> str:
    """
    A reply ends. Returns what the agent is asked to do before it stops, in the form that its tool takes: Claude Code
    calls the other one an error, and Codex knows only that one.
    """
    turn = {"turn_id": "t1"} if talk.tool == "codex" else {}
    event = {
        "hook_event_name": "Stop",
        "session_id": talk.window.session,
        "cwd": str(talk.window.place),
        "transcript_path": str(talk.record),
        "stop_hook_active": False,
        **turn,
        **more,
    }
    env = RUN_BY_A_PROGRAM[talk.tool] if by_a_program else {}
    done = talk.window.keeper("hook", "--save", stdin=json.dumps(event), env=env)
    assert (done.returncode, done.stderr) == (0, "")
    if not done.stdout:
        return ""
    answer = json.loads(done.stdout)
    if talk.tool == "codex":
        assert answer == {"decision": "block", "reason": answer["reason"]}
        return answer["reason"]
    text = answer["hookSpecificOutput"]["additionalContext"]
    assert answer == {"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": text}}
    return text


@pytest.fixture
def on(repo: Repo, tmp_path: Path) -> Repo:
    """
    Only the automatic handoff is switched on. A session is shortened at 100,000, so the point is at 75,000.
    """
    set_nothing(repo, tmp_path)
    repo.configure(handoff={**SWITCH, "shortened_at": 100_000})
    repo.commit()
    return repo


@pytest.fixture(params=[Talk, CodexTalk], ids=["claude", "codex"])
def talk(on: Repo, request: pytest.FixtureRequest) -> Iterator[Talk]:
    """
    A session that has room at first.
    """
    opened = request.param(on)
    opened.answer(20_000)
    yield opened
    opened.window.close()


def test_past_the_point_the_agent_is_asked_once_to_save(talk: Talk) -> None:
    talk.answer(74_999)
    assert end(talk) == ""
    talk.answer(76_000)
    asked = end(talk)
    assert "76% of the way" in asked
    assert f".agents/skills/{SKILL}" in asked
    assert "Handoff saved." in asked
    talk.answer(80_000)
    assert end(talk) == ""


def test_after_a_shortening_it_counts_again(talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk)
    for _ in range(2):
        talk.shorten()
        assert end(talk) == ""  # nobody knows yet how full it is
        talk.answer(30_000)
        assert end(talk) == ""
        talk.answer(76_000)
        assert end(talk)
        assert end(talk) == ""


def test_a_session_that_goes_on_because_of_a_hook_is_left_alone(talk: Talk) -> None:
    """
    That hook can be somebody else's, so this one waits for the next reply and doesn't count as asked.
    """
    talk.answer(76_000)
    assert end(talk, stop_hook_active=True) == ""
    assert end(talk)


def test_a_reply_that_went_past_the_end_at_once_is_asked_too(talk: Talk) -> None:
    """
    It gets shortened with the next message, so this is the last moment.
    """
    talk.answer(104_000)
    assert "104% of the way" in end(talk)
    assert end(talk) == ""


def test_a_helper_does_not_use_it_up(talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk, agent_id="h1") == ""
    assert end(talk)


def test_a_session_that_a_program_started_is_left_alone(talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk, by_a_program=True) == ""
    assert end(talk)


def test_a_session_that_began_above_the_point_is_left_alone(talk: Talk) -> None:
    talk.record.write_text("", encoding="utf-8")
    talk.answer(76_000)
    assert end(talk) == ""
    talk.answer(90_000)
    assert end(talk) == ""


def test_the_point_is_the_one_of_the_reminder(on: Repo, talk: Talk) -> None:
    on.configure(handoff={**SWITCH, "shortened_at": 100_000, "remind_at_percent": 50})
    talk.answer(49_999)
    assert end(talk) == ""
    talk.answer(50_000)
    assert "50% of the way" in end(talk)


@pytest.mark.parametrize("settings", [{}, {"save_by_itself": False}, {"pick_up": True, "remind": True}])
def test_without_its_switch_nobody_is_asked(on: Repo, talk: Talk, settings: dict[str, bool]) -> None:
    on.configure(handoff={**settings, "shortened_at": 100_000})
    talk.answer(76_000)
    assert end(talk) == ""


def test_with_home_keeper_off_nobody_is_asked(on: Repo, talk: Talk) -> None:
    on.configure(mode="off", handoff={**SWITCH, "shortened_at": 100_000})
    talk.answer(76_000)
    assert end(talk) == ""


def test_where_the_skill_is_missing_nobody_is_asked(on: Repo, talk: Talk) -> None:
    (on.path / ".agents/skills" / SKILL).unlink()
    talk.answer(76_000)
    assert end(talk) == ""


def test_in_a_worktree_the_session_is_not_asked_again(on: Repo, talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk)
    talk.window.place = add_worktree(on)
    assert end(talk) == ""


def test_the_other_hook_at_the_end_of_a_reply_asks_nothing(talk: Talk) -> None:
    """
    It runs beside the agent, so nobody hears its answer in time.
    """
    talk.answer(76_000)
    assert talk.window.tell("Stop", transcript_path=str(talk.record)) == NOTHING
    assert end(talk)


def test_a_handoff_that_was_saved_in_this_reply_is_enough(talk: Talk) -> None:
    """
    Because the person asked for it. The agent isn't stopped in the middle of its questions about it.
    """
    talk.answer(76_000)
    talk.say("/home-handoff")
    talk.window.save("The shed")
    assert end(talk) == ""
    talk.say("yes, all of it")
    talk.answer(80_000)
    assert end(talk) == ""


def test_an_earlier_handoff_does_not_take_its_place(talk: Talk) -> None:
    talk.say("/home-handoff")
    talk.window.save("The shed")
    assert end(talk) == ""
    talk.say("paint the door")
    talk.answer(76_000)
    assert end(talk)


@NEEDS_CLOSED_FILES
def test_one_that_was_saved_in_a_sandbox_is_enough_too(on: Repo, talk: Talk) -> None:
    talk.answer(76_000)
    talk.say("/home-handoff")
    talk.window.place = add_worktree(on)
    with refuse_to_write(on.path / ".home-keeper/work/handoffs"), refuse_to_write(on.path / ".home-keeper/work"):
        assert "It is in this worktree for now" in talk.window.save("The shed")
    assert end(talk) == ""


def test_the_new_session_gets_what_was_saved(talk: Talk) -> None:
    """
    Without the switch of the pick-up, because this one stands for the whole of it.
    """
    talk.window.start("s1")
    assert "After /clear, the new session gets it by itself." in talk.window.save("The shed", "Next: paint the door.")
    assert talk.window.clear("s2").agent.endswith("Next: paint the door.")


def test_a_shortened_session_gets_back_what_it_saved(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed", "Next: paint the door.")
    assert talk.window.start("s1", "compact").agent.endswith("Next: paint the door.")
