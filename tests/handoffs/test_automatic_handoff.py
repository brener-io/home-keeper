"""
A handoff that the agent saves without being asked: between two steps or at the end of a reply, past the point of the
reminder, and once more at 90%.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, WINDOWS
from talks import COMMANDS, MENTIONS, SKILL, CodexTalk, Talk, set_nothing
from windows import NOTHING, add_worktree, refuse_to_write

SWITCH = {"save_by_itself": True}
WORN_OUT = "home-keeper: This conversation is worn out. Your handoff is saved. Type /clear now."
WORN_OUT_BUT = (
    "home-keeper: This conversation is worn out. Your handoff is saved. Type /clear once all your files are committed"
    " and nothing runs in the background."
)
A_LATER_ONE_FAILED = " A later handoff wasn't saved, so newer work can be missing."
STARTS_BEFORE = 5  # of Git for one message, in the last version without the automatic handoff
RUNNING = {"id": "b1", "type": "subagent", "status": "running", "description": "Count the loaves"}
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
    What home-keeper answers to the hook that the agent waits for. At the end of a reply, Claude Code tells it what
    still runs in the background, and Codex says nothing about that.
    """
    turn: dict[str, Any] = {"turn_id": "t1"} if talk.tool == "codex" else {}
    if talk.tool == "claude" and event == "Stop":
        turn = {"background_tasks": [], "session_crons": []}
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


def say_at_the_end(talk: Talk, **more: object) -> str:
    """
    What the person reads when a reply is over that went on for the handoff.
    """
    answer = ask(talk, "Stop", False, stop_hook_active=True, **more)
    assert set(answer) <= {"systemMessage"}
    return answer.get("systemMessage", "")


def end(talk: Talk, by_a_program: bool = False, stop_hook_active: bool = False, **more: object) -> str:
    """
    A reply ends. Returns what the agent is asked to do before it stops, in the form that its tool takes: Claude Code
    calls the other one an error, and Codex knows only that one. It is empty when only the person hears something.
    """
    answer = ask(talk, "Stop", by_a_program, stop_hook_active=stop_hook_active, **more)
    if answer.keys() <= {"systemMessage"}:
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


def test_where_the_skill_is_missing_the_person_hears_at_the_start_how_to_add_it(on: Repo, talk: Talk) -> None:
    """
    Such as somebody who has just got a copy of the project.
    """
    skill = on.path / ".agents/skills" / SKILL
    skill.unlink()
    for source in ("startup", "clear", "resume"):
        told = talk.window.start("s1", source)
        assert "\n" not in told.person
        assert "No handoff is saved by itself" in told.person
        assert "doesn't have the skill home-handoff" in told.person
        assert "docs/guide/install.md" in told.person
    assert talk.hear_of_shortening() == NOTHING
    on.configure(handoff={"remind": True})
    assert talk.window.start("s1") == NOTHING
    on.configure(handoff=SWITCH)
    skill.touch()
    assert talk.window.start("s1").person == ""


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


@pytest.mark.parametrize("message", COMMANDS)
def test_each_way_to_type_the_command_asks_for_a_handoff(talk: Talk, message: str) -> None:
    talk.answer(91_000)
    talk.say(message)
    assert step(talk) == ""


@pytest.mark.parametrize("message", MENTIONS)
def test_a_message_that_only_names_the_skill_does_not_ask_for_a_handoff(talk: Talk, message: str) -> None:
    talk.answer(91_000)
    talk.say(message)
    assert step(talk)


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


@pytest.mark.skipif(WINDOWS, reason="the stand-in is a shell script")
def test_a_message_starts_git_no_more_often_than_before_this_existed(on: Repo, tmp_path: Path) -> None:
    """
    Every message of the person waits for it, also in a project that has it switched off.
    """
    on.configure(handoff={})
    stubs, ran = tmp_path / "stubs", tmp_path / "ran"
    stubs.mkdir()
    git = shutil.which("git", path=on.env["PATH"])
    (stubs / "git").write_text(f"#!/bin/sh\necho git >> '{ran}'\nexec '{git}' \"$@\"\n", encoding="utf-8")
    (stubs / "git").chmod(0o755)
    on.env["PATH"] = f"{stubs}{os.pathsep}{on.env['PATH']}"
    assert on.tell("UserPromptSubmit", session_id="s1", prompt="paint the door") == {}
    assert 0 < len(ran.read_text(encoding="utf-8").splitlines()) <= STARTS_BEFORE


def test_what_the_last_answer_holds_is_found_behind_a_long_text(talk: Talk) -> None:
    """
    The record is read from its end, in parts, and a line can be longer than one.
    """
    talk.answer(76_000)
    for letters in (1_000, 70_000, 400_000):
        talk.add({"type": "user", "message": {"content": "é" * letters}})
    assert "76% of the way" in step(talk)


def say_not_saved(talk: Talk) -> str:
    command = {"claude": "/home-handoff", "codex": "$home-handoff"}[talk.tool]
    return f"home-keeper: Your handoff wasn't saved. To save one now, type {command}"


def test_the_person_hears_once_that_nothing_was_saved(talk: Talk) -> None:
    for _ in range(2):
        talk.answer(76_000)
        assert end(talk)
        assert say_at_the_end(talk) == say_not_saved(talk)
        talk.answer(91_000)
        assert end(talk)
        assert say_at_the_end(talk) == ""
        talk.shorten()
        talk.answer(30_000)
        assert say_at_the_end(talk) == ""


def test_the_person_hears_it_at_the_end_of_a_long_job(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk)
    assert step(talk) == ""
    assert ask(talk, "Stop", stop_hook_active=False) == {"systemMessage": say_not_saved(talk)}


def test_a_handoff_that_was_saved_needs_no_line(talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk)
    save_when_asked(talk)
    assert say_at_the_end(talk) == ""


def test_a_first_handoff_does_not_hide_that_the_second_was_not_saved(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.make_older()
    talk.answer(91_000)
    assert step(talk)
    assert say_at_the_end(talk) == say_not_saved(talk)


def test_a_person_who_asks_for_it_already_does_not_hear_it(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk)
    talk.say("/home-handoff")  # after they stopped the agent
    assert say_at_the_end(talk) == ""


def test_after_a_shortening_the_person_hears_that_nothing_was_saved_before_it(talk: Talk) -> None:
    """
    It came in the middle of a job. Nothing holds it up.
    """
    talk.answer(76_000)
    assert step(talk)
    assert talk.hear_of_shortening().person == say_not_saved(talk)
    talk.answer(30_000)
    assert say_at_the_end(talk) == ""
    assert talk.hear_of_shortening().person == ""


def test_a_shortening_says_nothing_when_all_was_saved_or_nobody_was_asked(talk: Talk) -> None:
    talk.answer(74_000)
    assert talk.hear_of_shortening().person == ""
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    assert talk.hear_of_shortening(hours=1).person == ""


def test_a_shortening_right_after_the_second_question_is_no_loss(talk: Talk) -> None:
    """
    The agent had no time to answer it, and gets back what it saved at the first one.
    """
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.make_older()
    talk.answer(94_000)
    assert step(talk)
    told = talk.hear_of_shortening()
    assert "Next: paint the door." in told.agent
    assert told.person == ""


def test_a_handoff_from_before_the_last_shortening_does_not_hide_a_loss(talk: Talk) -> None:
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.make_older()
    talk.shorten(hours=0)
    talk.answer(76_000)
    assert step(talk)
    told = talk.hear_of_shortening(hours=1)
    assert "Next: paint the door." not in told.agent
    assert told.person == say_not_saved(talk)


def test_a_handoff_that_was_used_and_deleted_later_was_saved_all_the_same(on: Repo, talk: Talk) -> None:
    talk.answer(76_000)
    assert end(talk)
    save_when_asked(talk)
    assert say_at_the_end(talk) == ""
    (on.path / ".home-keeper/work/handoffs/s1.json").unlink()
    assert say_at_the_end(talk) == ""


def test_the_reminder_stays_away_where_the_agent_saves(on: Repo, talk: Talk) -> None:
    on.configure(handoff={**SWITCH, "remind": True, "shortened_at": 100_000})
    talk.answer(76_000)
    assert talk.say() == NOTHING


def wear_out(talk: Talk) -> None:
    """
    It is nearly full right after it was shortened, and the agent saves the handoff.
    """
    talk.shorten()
    talk.answer(80_000)
    assert step(talk)
    save_when_asked(talk)


def test_the_point_is_where_the_agent_saves(on: Repo, talk: Talk) -> None:
    on.configure(handoff={**SWITCH, "shortened_at": 100_000})
    shown = talk.window.handoff("point")
    assert (shown.returncode, shown.stderr) == (0, "")
    assert "The agent saves a handoff at 75% of that, 75,000 tokens" in shown.stdout
    assert "reminder" not in shown.stdout


def test_a_session_that_is_full_again_at_once_is_called_worn_out_when_its_handoff_is_saved(talk: Talk) -> None:
    """
    In Codex nobody tells the script what still runs, so there the person hears what to look at first.
    """
    for _ in range(2):
        wear_out(talk)
        assert say_at_the_end(talk) == {"claude": WORN_OUT, "codex": WORN_OUT_BUT}[talk.tool]
        assert say_at_the_end(talk) == ""


def test_a_handoff_that_is_saved_at_the_end_of_a_reply_is_called_saved(talk: Talk) -> None:
    talk.shorten()
    talk.answer(80_000)
    assert end(talk)
    save_when_asked(talk)
    talk.answer(81_000)  # "Handoff saved."
    assert say_at_the_end(talk) == {"claude": WORN_OUT, "codex": WORN_OUT_BUT}[talk.tool]


def test_work_after_the_save_is_not_called_saved(talk: Talk) -> None:
    """
    The handoff at 90% saves that too, and then it is true.
    """
    wear_out(talk)
    assert step(talk) == ""
    talk.answer(85_000)
    assert say_at_the_end(talk) == ""
    talk.answer(91_000)
    assert end(talk)
    save_when_asked(talk)
    assert say_at_the_end(talk) == {"claude": WORN_OUT, "codex": WORN_OUT_BUT}[talk.tool]


@pytest.fixture
def claude(on: Repo) -> Iterator[Talk]:
    opened = Talk(on)
    opened.answer(20_000)
    yield opened
    opened.window.close()


@pytest.mark.parametrize("waiting", ["background_tasks", "session_crons"])
def test_nobody_is_told_to_clear_while_work_still_runs(claude: Talk, waiting: str) -> None:
    """
    Because /clear would end it. When it is done, Claude Code starts a reply by itself, and the end of that one tells.
    """
    wear_out(claude)
    assert say_at_the_end(claude, **{waiting: [RUNNING]}) == ""
    assert say_at_the_end(claude, **{waiting: [RUNNING]}) == ""
    assert ask(claude, "Stop", stop_hook_active=False) == {"systemMessage": WORN_OUT}
    assert say_at_the_end(claude) == ""


def test_what_the_person_said_after_the_save_is_not_called_saved(claude: Talk) -> None:
    """
    The line waited for what ran in the background, and then the person went on.
    """
    wear_out(claude)
    assert say_at_the_end(claude, background_tasks=[RUNNING]) == ""
    claude.say("We agreed: sell the shed.")
    claude.answer(82_000)
    assert say_at_the_end(claude) == ""


def test_an_older_claude_code_that_does_not_say_what_runs_gets_the_careful_words(claude: Talk) -> None:
    wear_out(claude)
    assert say_at_the_end(claude, background_tasks=None, session_crons=None) == WORN_OUT_BUT


def test_with_files_that_are_not_committed_the_person_hears_to_do_that_first(on: Repo, claude: Talk) -> None:
    """
    As the skill, which calls that not safe to clear yet.
    """
    on.write("plan.md", "Paint the door.\n")
    wear_out(claude)
    assert say_at_the_end(claude) == WORN_OUT_BUT
    assert say_at_the_end(claude) == ""


def test_the_folder_of_another_worktree_is_no_file_to_commit(on: Repo, claude: Talk) -> None:
    add_worktree(on, "paint")
    wear_out(claude)
    assert say_at_the_end(claude) == WORN_OUT


def test_a_handoff_from_before_the_last_question_is_not_called_saved(claude: Talk) -> None:
    wear_out(claude)
    assert say_at_the_end(claude, background_tasks=[RUNNING]) == ""
    claude.make_older()
    claude.answer(91_000)
    assert step(claude)
    assert say_at_the_end(claude) == say_not_saved(claude)
    assert say_at_the_end(claude) == ""


def test_without_a_handoff_since_the_shortening_nothing_is_called_worn_out(talk: Talk) -> None:
    talk.window.save("The shed")
    talk.make_older()
    talk.shorten(hours=0)
    talk.answer(80_000)
    assert end(talk)
    assert say_at_the_end(talk) == say_not_saved(talk)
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


ASKS_LATER = '"Never written down"'


@pytest.mark.parametrize("settings", [SWITCH, {**SWITCH, "remind": True}])
@pytest.mark.parametrize("source", ["startup", "clear", "compact"])
def test_the_agent_hears_that_it_asks_later_about_what_is_in_no_note(
    on: Repo, talk: Talk, settings: dict[str, bool], source: str
) -> None:
    """
    In the same line as the offer, because the person gets both at once: when the job is finished.
    """
    on.configure(handoff=settings)
    told = talk.window.start("s1", source)
    assert told.person == ""
    assert "\n" not in told.agent
    assert "offers a handoff" in told.agent
    assert ASKS_LATER in told.agent
    assert f".agents/skills/{SKILL}" in told.agent
    assert talk.window.start("s1", "resume") == NOTHING


def test_with_only_the_old_switch_the_offer_is_as_it_was(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"remind": True})
    told = talk.window.start("s1")
    assert "offers a handoff" in told.agent
    assert ASKS_LATER not in told.agent


def test_the_new_session_gets_what_was_saved(talk: Talk) -> None:
    """
    Without the switch of the pick-up, because this one stands for the whole of it.
    """
    talk.window.start("s1")
    assert "After /clear, the new session gets it by itself." in talk.window.save("The shed", "Next: paint the door.")
    handoff, offer = talk.window.clear("s2").agent.rsplit("\n\n", 1)
    assert handoff.endswith("Next: paint the door.")
    assert ASKS_LATER in offer


def test_after_a_clear_the_new_session_hears_that_a_later_save_failed(talk: Talk) -> None:
    talk.window.start("s1")
    talk.answer(76_000)
    assert step(talk)
    save_when_asked(talk)
    talk.make_older()
    talk.shorten(hours=0)
    talk.answer(76_000)
    assert step(talk)
    assert "There is only an older one" in talk.hear_of_shortening(hours=1).agent
    before, text = talk.window.clear("s2").agent.split("\n\nNext: paint the door.")
    assert before.startswith("Handoff: The shed\n")
    assert f"the person has cleared it.{A_LATER_ONE_FAILED} It was true" in before
    assert A_LATER_ONE_FAILED not in text


def test_a_second_clear_before_any_message_says_that_again(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed")
    talk.make_older()
    talk.answer(76_000)
    assert step(talk)
    for session in ("s2", "s3"):
        assert A_LATER_ONE_FAILED in talk.window.clear(session).agent


def test_after_a_later_save_that_worked_a_clear_says_nothing_of_the_one_that_failed(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed")
    talk.make_older()
    talk.answer(76_000)
    assert step(talk)
    assert say_at_the_end(talk) == say_not_saved(talk)
    talk.answer(91_000)
    assert step(talk)
    save_when_asked(talk, "Next: oil the hinges.")
    told = talk.window.clear("s2").agent
    assert "left this for you, and the person has cleared it. It was true when it was written" in told
    assert "Next: oil the hinges." in told
    assert A_LATER_ONE_FAILED not in told


def test_after_a_failed_save_that_the_person_asked_for_a_clear_says_it_too(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed")
    talk.make_older()
    talk.answer(76_000)
    assert step(talk)
    assert say_at_the_end(talk) == say_not_saved(talk)
    talk.say("/home-handoff")
    assert say_at_the_end(talk) == ""
    assert A_LATER_ONE_FAILED in talk.window.clear("s2").agent


def test_in_a_session_with_room_a_clear_says_it_too(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed")
    talk.make_older()
    talk.answer(20_000)
    talk.say("/home-handoff")
    assert A_LATER_ONE_FAILED in talk.window.clear("s2").agent


def test_after_a_save_that_the_person_asked_for_a_clear_says_nothing_of_a_failed_one(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed")
    talk.make_older()
    talk.say("/home-handoff")
    talk.window.save("The shed", "Next: oil the hinges.")
    told = talk.window.clear("s2").agent
    assert "Next: oil the hinges." in told
    assert A_LATER_ONE_FAILED not in told


def test_a_full_one_arrives_whole_with_that_sentence_too(on: Repo, talk: Talk) -> None:
    talk.window.start("s1")
    talk.answer(76_000)
    assert step(talk)
    refused = talk.window.handoff("save", stdin="The shed\n\n" + "x" * 10_000)
    full = "x" * (10_000 - int(refused.stderr.split("at least ")[1].split()[0]))
    save_when_asked(talk, full)
    talk.make_older()
    talk.answer(91_000)
    assert step(talk)
    talk.window.place = add_worktree(on)
    told = talk.window.clear("s2").agent
    assert f"{A_LATER_ONE_FAILED} It was saved in the main folder" in told
    assert full in told
    assert len(told.encode()) <= 10_000


def test_a_shortened_session_gets_back_what_it_saved(talk: Talk) -> None:
    talk.window.start("s1")
    talk.window.save("The shed", "Next: paint the door.")
    handoff, offer = talk.hear_of_shortening().agent.rsplit("\n\n", 1)
    assert handoff.endswith("Next: paint the door.")
    assert ASKS_LATER in offer
