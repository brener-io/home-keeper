"""
A handoff that the agent saves without being asked: between two steps or at the end of a reply, past the point of the
reminder, and once more at 90%.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, WINDOWS
from talks import SKILL, CodexTalk, Talk, set_nothing
from windows import NOTHING, add_worktree, refuse_to_write

SWITCH = {"save_by_itself": True}
WORN_OUT = "home-keeper: This conversation is worn out. Your handoff is saved. Type /clear now."
SIX_AT_ONCE = """
import subprocess, sys
told = sys.stdin.buffer.read()
run = [sys.executable, sys.argv[1], "hook", "--save"]
hooks = [subprocess.Popen(run, stdin=subprocess.PIPE) for _ in range(6)]
for hook in hooks:
    hook.stdin.write(told)
    hook.stdin.close()
sys.exit(max(hook.wait() for hook in hooks))
"""
RUN_BY_A_PROGRAM = {"claude": {"CLAUDE_CODE_EXECPATH": "/bin/claude"}, "codex": {"CODEX_THREAD_ID": "s0"}}


def ask(talk: Talk, event: str, by_a_program: bool = False, **more: object) -> dict[str, Any]:
    """
    What home-keeper answers to the hook that the agent waits for.
    """
    turn = {"turn_id": "t1"} if talk.tool == "codex" else {}
    told = {
        "hook_event_name": event,
        "session_id": talk.window.session,
        "cwd": str(talk.window.place),
        "transcript_path": str(talk.record),
        **turn,
        **more,
    }
    env = RUN_BY_A_PROGRAM[talk.tool] if by_a_program else {}
    done = talk.window.keeper("hook", "--save", stdin=json.dumps(told), env=env)
    assert (done.returncode, done.stderr) == (0, "")
    return json.loads(done.stdout) if done.stdout else {}


def step(talk: Talk, by_a_program: bool = False, **more: object) -> str:
    """
    The agent runs a command, and that is done. Returns what it is asked to do before it goes on, in the one form that
    both tools take.
    """
    talk.work()
    answer = ask(talk, "PostToolUse", by_a_program, tool_name="Bash", tool_input={"command": "make"}, **more)
    if not answer:
        return ""
    text = answer["hookSpecificOutput"]["additionalContext"]
    assert answer == {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}
    return text


def save_when_asked(talk: Talk, text: str = "Next: paint the door.") -> None:
    talk.work()
    talk.window.save("The shed", text)


def say_at_the_end(talk: Talk) -> str:
    """
    What the person reads when a reply is over that went on for the handoff.
    """
    answer = ask(talk, "Stop", stop_hook_active=True)
    assert set(answer) <= {"systemMessage"}
    return answer.get("systemMessage", "")


def end(talk: Talk, by_a_program: bool = False, stop_hook_active: bool = False, **more: object) -> str:
    """
    A reply ends. Returns what the agent is asked to do before it stops, in the form that its tool takes: Claude Code
    calls the other one an error, and Codex knows only that one.
    """
    answer = ask(talk, "Stop", by_a_program, stop_hook_active=stop_hook_active, **more)
    if not answer:
        return ""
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


def test_in_a_long_job_the_agent_is_asked_between_two_steps(talk: Talk) -> None:
    talk.answer(74_999)
    assert step(talk) == ""
    talk.answer(76_000)
    asked = step(talk)
    assert "76% of the way" in asked
    assert f".agents/skills/{SKILL}" in asked
    assert "go on with your work" in asked
    talk.answer(80_000)
    assert step(talk) == ""


@pytest.mark.parametrize(("first", "then"), [(step, end), (end, step)], ids=["step first", "reply first"])
def test_a_step_and_the_end_of_a_reply_ask_once_together(
    talk: Talk, first: Callable[[Talk], str], then: Callable[[Talk], str]
) -> None:
    for tokens in (76_000, 91_000):
        talk.answer(tokens)
        assert first(talk)
        assert then(talk) == ""
    talk.shorten()
    talk.answer(30_000)
    assert first(talk) == ""
    for tokens in (76_000, 91_000):
        talk.answer(tokens)
        assert first(talk)
        assert then(talk) == ""


def test_a_step_of_a_helper_or_in_a_session_of_a_program_does_not_use_it_up(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk, agent_id="h1") == ""
    assert step(talk, by_a_program=True) == ""
    assert step(talk)


def test_after_more_work_it_is_saved_once_more_and_only_the_last_one_is_kept(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.answer(89_999)
    assert step(talk) == ""
    talk.answer(90_000)
    assert "90% of the way" in step(talk)
    save_when_asked(talk, "Next: hang the door.")
    talk.answer(97_000)
    assert step(talk) == ""
    assert end(talk) == ""
    [kept] = (talk.window.repo.path / ".home-keeper/work/handoffs").iterdir()
    assert "hang the door" in kept.read_text(encoding="utf-8")


def test_without_work_after_the_save_it_is_not_saved_again(talk: Talk) -> None:
    """
    The step that saved it is no work. What comes later still counts.
    """
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.answer(91_000)
    assert ask(talk, "PostToolUse", tool_name="Bash") == {}
    assert end(talk) == ""
    assert step(talk)


def test_after_a_message_of_the_person_it_is_saved_again(talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk)
    save_when_asked(talk)
    talk.say("paint it green")
    talk.answer(91_000)
    assert end(talk)


def test_a_session_that_passes_both_points_at_once_is_asked_once(talk: Talk) -> None:
    talk.answer(93_000)
    assert "93% of the way" in step(talk)
    talk.answer(95_000)
    assert step(talk) == ""
    assert end(talk) == ""


def test_steps_that_end_together_ask_once(talk: Talk) -> None:
    """
    Both tools can take several at a time, and each has a hook of its own.
    """
    talk.answer(76_000)
    talk.work()
    event = {"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": str(talk.window.place), "tool_name": "Bash"}
    told = json.dumps({**event, "transcript_path": str(talk.record)})
    done = talk.window.run(sys.executable, "-c", SIX_AT_ONCE, str(SCRIPT), stdin=told)
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.count("save a handoff now") == 1


def test_a_handoff_that_the_person_asks_for_is_not_interrupted(talk: Talk) -> None:
    talk.answer(91_000)
    talk.say("/home-handoff")
    assert step(talk) == ""
    assert end(talk) == ""


def test_a_long_job_after_a_handoff_in_the_same_reply_is_asked(talk: Talk) -> None:
    talk.say("/home-handoff and then build the shed")
    save_when_asked(talk)
    talk.answer(76_000)
    assert step(talk)


@pytest.mark.skipif(WINDOWS, reason="the stand-ins are shell scripts")
def test_far_from_the_point_no_program_is_started(talk: Talk, tmp_path: Path) -> None:
    stubs, ran = tmp_path / "stubs", tmp_path / "ran"
    stubs.mkdir()
    for name in ("git", "ps"):
        (stubs / name).write_text(f"#!/bin/sh\necho {name} >> '{ran}'\nexit 1\n", encoding="utf-8")
        (stubs / name).chmod(0o755)
    told = {"session_id": "s1", "cwd": str(talk.window.place), "transcript_path": str(talk.record)}
    event = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Bash", **told})
    path = {"PATH": f"{stubs}{os.pathsep}{talk.window.repo.env['PATH']}"}
    for tokens, is_near in ((74_999, False), (76_000, True)):
        talk.answer(tokens)
        assert talk.window.keeper("hook", "--save", stdin=event, env=path).stdout == ""
        assert ran.exists() == is_near


def test_what_the_last_answer_holds_is_found_behind_a_long_text(talk: Talk) -> None:
    """
    The record is read from its end, in parts, and a line can be longer than one.
    """
    talk.answer(76_000)
    for letters in (1_000, 70_000, 400_000):
        talk.add({"type": "user", "message": {"content": "é" * letters}})
    assert "76% of the way" in step(talk)


def test_a_session_that_is_full_again_at_once_is_called_worn_out_when_its_handoff_is_saved(talk: Talk) -> None:
    for _ in range(2):
        talk.shorten()
        talk.answer(80_000)
        assert step(talk)
        save_when_asked(talk)
        assert say_at_the_end(talk) == WORN_OUT
        assert say_at_the_end(talk) == ""


def test_without_a_handoff_since_the_shortening_nothing_is_called_worn_out(talk: Talk) -> None:
    talk.window.save("The shed")
    talk.shorten(minutes=1)  # later than that one, which is an old one now
    talk.answer(80_000)
    assert end(talk)
    assert say_at_the_end(talk) == ""


def test_a_session_that_had_room_is_not_called_worn_out(talk: Talk) -> None:
    talk.shorten()
    talk.answer(30_000)
    talk.answer(80_000)
    assert end(talk)
    save_when_asked(talk)
    assert say_at_the_end(talk) == ""


def test_the_reminder_leaves_a_worn_out_session_to_that_message(on: Repo, talk: Talk) -> None:
    on.configure(handoff={**SWITCH, "remind": True, "shortened_at": 100_000})
    talk.shorten()
    talk.answer(80_000)
    assert talk.say() == NOTHING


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
