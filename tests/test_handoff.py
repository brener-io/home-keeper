"""
One session saves a handoff, and the next one gets it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import MARKS, SCRIPT, Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_PS, put_under, stub_ps
from windows import NOTHING, Window, add_worktree

ON = {"pick_up": True}
PS = shutil.which("ps")  # the real one


def change(repo: Repo, session: str, **fields: object) -> None:
    """
    What is kept of a handoff, such as the time when it was saved.
    """
    file = repo.path / f".home-keeper/work/handoffs/{session}.json"
    file.write_text(json.dumps({**json.loads(file.read_text(encoding="utf-8")), **fields}), encoding="utf-8")


def leave_unused(window: Window, *ages: float) -> None:
    """
    Handoffs of sessions that ended, s1 being so many days old, and s2, and so on. None was ever used.
    """
    for number, age in enumerate(ages, 1):
        window.session = f"s{number}"
        window.save(f"Job {number}")
        change(window.repo, f"s{number}", saved=days_ago(age))


def day(days: float) -> str:
    """
    The date, so many days from now.
    """
    return time.strftime("%Y-%m-%d", time.localtime(time.time() + days * 24 * 3600))


def days_ago(days: float) -> int:
    return int(time.time() - days * 24 * 3600)


@contextmanager
def refuse_to_write(folder: Path) -> Generator[None]:
    """
    As the sandbox of Codex does for a command in a worktree, with the main folder. A hook isn't in the sandbox.
    """
    folder.chmod(0o555)
    yield
    folder.chmod(0o755)


@pytest.fixture
def on(repo: Repo) -> Repo:
    """
    A repo where the pick-up is switched on.
    """
    repo.configure(handoff=ON)
    repo.commit()
    return repo


@pytest.fixture
def window(on: Repo) -> Iterator[Window]:
    opened = Window(on)
    yield opened
    opened.close()


@pytest.fixture
def other(on: Repo) -> Iterator[Window]:
    opened = Window(on)
    yield opened
    opened.close()


def test_after_a_clear_the_new_session_has_the_handoff(window: Window) -> None:
    window.start("s1")
    window.say("paint the shed")
    window.save("The shed", "Next: paint the door.")
    told = window.clear("s2")
    first, second = told.agent.splitlines()[:2]
    assert first == "Handoff: The shed"
    assert second.startswith(time.strftime("Written %Y-%m-%d "))
    assert "on branch main" in second
    assert "Next: paint the door." in told.agent
    assert "The shed" in told.person


def test_a_second_clear_before_any_message_gives_it_again(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.clear("s3").agent.startswith("Handoff: The shed\n")
    assert window.clear("s4").agent.startswith("Handoff: The shed\n")


def test_it_is_used_at_the_first_message(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.clear("s3") == NOTHING


def test_a_used_one_stays_for_when_the_new_session_crashes(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    window.clear("s2")
    window.say()
    window.start("s3")
    assert "s1" in (listed := window.handoff("list").stdout)
    assert "The shed" in listed
    assert "used" in listed
    assert "Next: paint the door." in window.handoff("take", "s1").stdout


def test_a_message_in_the_session_that_saved_it_does_not_use_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.say("thanks")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_nothing_saved_gives_nothing_after_a_clear(window: Window, other: Window) -> None:
    other.start("o1")
    other.save("The roof")
    window.start("s1")
    assert window.clear("s2") == NOTHING


def test_two_sessions_cleared_at_once_each_get_their_own(window: Window, other: Window) -> None:
    window.start("s1")
    other.start("o1")
    window.save("The shed")
    other.save("The roof")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")
    assert other.clear("o2").agent.startswith("Handoff: The roof\n")
    window.say()
    assert window.clear("s3") == NOTHING
    assert other.clear("o3").agent.startswith("Handoff: The roof\n")


def test_a_second_handoff_replaces_the_first_and_starts_unused(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    window.start("s1", "resume")
    window.save("The gate")
    assert window.handoff("list").stdout.count("s1") == 1
    assert window.clear("s3").agent.startswith("Handoff: The gate\n")


def test_a_new_one_after_a_used_one(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    window.save("The gate")
    assert window.clear("s3").agent.startswith("Handoff: The gate\n")


def test_a_shortened_session_gets_its_own_back_each_time(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    for _ in range(2):
        assert window.start("s1", "compact").agent.startswith("Handoff: The shed\n")
        window.say()
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_a_shortened_session_does_not_get_one_of_another_session(window: Window, other: Window) -> None:
    other.start("o1")
    other.save("The roof")
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.start("s2", "compact") == NOTHING


def test_a_new_session_hears_which_ones_wait(window: Window, other: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    other.start("o1")
    other.save("The roof")
    told = window.start("s2")
    assert "2 handoffs are waiting" in told.agent
    assert "\n" not in told.agent
    today = time.strftime("%Y-%m-%d ")
    for subject, session in (("The shed", "s1"), ("The roof", "o1")):
        assert f'"{subject}" of {today}' in told.agent
        assert f'"{subject}" of {today}' in told.person
        assert f"({session})" in told.agent
    assert "Ask" in told.agent
    assert "paint the door" not in told.agent


def test_a_new_session_hears_nothing_when_none_wait(window: Window) -> None:
    assert window.start("s1") == NOTHING
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.start("s3") == NOTHING


def test_one_that_was_taken_no_longer_waits(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    window.start("s2")
    taken = window.handoff("take", "s1")
    assert taken.returncode == 0
    assert taken.stdout.startswith("Handoff: The shed\n")
    assert "Next: paint the door." in taken.stdout
    assert window.start("s3") == NOTHING


def test_reading_your_own_one_does_not_use_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    assert "Next: paint the door." in window.handoff("take", "s1").stdout
    assert "waiting" in window.handoff("list").stdout
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_a_person_who_reads_one_does_not_use_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    window.clear("s2")
    assert "Next: paint the door." in window.repo.apart("handoff", "take", "s1").stdout
    assert window.clear("s3").agent.startswith("Handoff: The shed\n")


@pytest.mark.parametrize("source", ["resume", "fork"])
def test_an_old_session_and_a_copy_get_nothing(window: Window, source: str) -> None:
    window.start("s1")
    window.save("The shed")
    assert window.start("s1" if source == "resume" else "s2", source) == NOTHING


def test_after_going_back_a_clear_gives_the_one_of_that_session(window: Window, other: Window) -> None:
    window.start("s1")
    window.save("The shed")
    other.start("o1")
    other.start("s1", "resume")
    assert other.clear("o2").agent.startswith("Handoff: The shed\n")


def test_the_new_agent_hears_how_far_to_trust_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    for told in (window.start("s1", "compact").agent, window.clear("s2").agent, window.handoff("take", "s1").stdout):
        assert "branches, pull requests and tickets" in told
        assert "only for exactly what it names" in told


@NEEDS_PS
def test_a_process_number_that_is_used_again_is_another_program(on: Repo) -> None:
    """
    This failed now and then without a known cause, so it shows the programs above each hook when it does.
    """
    started, all_listed, above = (on.path.parent / name for name in ("started", "listed", "above"))
    started.write_text("2026", encoding="utf-8")
    # The real programs, but they started in the year that the test says. That is the number after the time, because a
    # process number can look like a year too.
    ps = rf"""
{PS} "$@" | sed "s/\(:[0-9][0-9]\) 20[0-9][0-9] /\1 $(cat '{started}') /" >'{all_listed}'
awk -v at=$PPID '{{ line[$1] = $0; by[$1] = $2 }}
    END {{ while (at in line) {{ print line[at]; at = by[at] }} print "" }}' '{all_listed}' >>'{above}'
cat '{all_listed}'"""
    window = Window(on, stubs=stub_ps(on.path.parent / "stubs", ps))
    window.start("s1")
    window.save("The shed")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n"), above.read_text(encoding="utf-8")
    started.write_text("2027", encoding="utf-8")
    assert "1 handoff is waiting" in window.clear("s3").agent, above.read_text(encoding="utf-8")
    window.close()


@NEEDS_PS
def test_a_clear_that_cannot_be_followed_is_like_a_new_session(on: Repo) -> None:
    window = Window(on, stubs=stub_ps(on.path.parent / "stubs", "echo 'not permitted' >&2; exit 1"))
    window.start("s1")
    assert "doesn't get it by itself" in window.save("The shed")
    assert "1 handoff is waiting" in window.clear("s2").agent
    window.close()


def test_a_program_with_two_sessions_open_is_like_a_new_session(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.start("s2")
    window.session = "s1"
    window.say()
    assert "1 handoff is waiting" in window.clear("s3").agent


def test_codex_gets_it_with_the_first_message(on: Repo) -> None:
    window = Window(on, "codex")
    window.start("s1")
    window.say()
    window.save("The shed")
    # Codex tells of the clear only when the person types, and tells of the message right after it.
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")
    window.say()
    assert window.clear("s3") == NOTHING
    window.close()


def test_a_helper_of_the_agent_gets_and_uses_nothing(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.tell("SessionStart", source="startup", agent_id="h1") == NOTHING
    window.tell("UserPromptSubmit", prompt="look around", agent_id="h1")
    assert window.clear("s3").agent.startswith("Handoff: The shed\n")


@pytest.mark.parametrize("settings", [{}, {"handoff": {}}, {"handoff": {"pick_up": False}}, {"mode": "off"}])
def test_the_pick_up_is_off_unless_the_settings_say_so(repo: Repo, settings: dict[str, object]) -> None:
    repo.configure(**({"handoff": ON} if "mode" in settings else {}), **settings)
    window = Window(repo)
    window.start("s1")
    assert "handoff take s1" in window.save("The shed")
    assert window.clear("s2") == NOTHING
    assert window.start("s3") == NOTHING
    assert window.handoff("take", "s1").stdout.startswith("Handoff: The shed\n")
    window.close()


def test_saving_says_if_the_next_session_gets_it_by_itself(window: Window) -> None:
    window.session = "s1"
    assert "handoff take s1" in window.save("The shed")  # no hook told of this session
    window.start("s1")
    assert "gets it by itself" in window.save("The shed")


def test_without_the_hook_for_a_start_saving_promises_nothing(window: Window) -> None:
    # The hooks of the sweep have the other two moments, so the script does see this session.
    window.session = "s1"
    window.say("paint the shed")
    window.tell("Stop")
    said = window.save("The shed")
    assert "by itself" in said
    assert "handoff take s1" in said
    window.start("s1", "resume")
    assert "handoff take" not in window.save("The shed")


def test_a_text_that_is_too_long_is_not_saved(window: Window) -> None:
    window.start("s1")
    refused = window.handoff("save", stdin="The shed\n\n" + "\u00e9" * 5000)
    assert refused.returncode == 2
    assert "Nothing was saved" in refused.stderr
    too_many = int(refused.stderr.split("at least ")[1].split()[0])
    assert window.clear("s2") == NOTHING
    fits = "x" + "\u00e9" * ((10_000 - too_many - 1) // 2)
    window.save("The shed", fits)
    told = window.start("s2", "compact").agent
    assert fits in told
    assert 9_900 < len(window.clear("s3").agent.encode()) <= 10_000


@pytest.mark.parametrize("given", ["", "\n\n", "Only a subject\n", "x" * 101 + "\n\ntext"])
def test_a_handoff_needs_a_short_subject_and_a_text(window: Window, given: str) -> None:
    window.start("s1")
    refused = window.handoff("save", stdin=given)
    assert refused.returncode == 2
    assert "first line" in refused.stderr
    assert window.handoff("list").stdout == "No handoffs here.\n"


def test_only_an_agent_saves_one(on: Repo) -> None:
    refused = on.apart("handoff", "save", stdin="The shed\n\nNext: paint the door.\n")
    assert refused.returncode == 2
    assert "Only an agent" in refused.stderr


def test_git_does_not_see_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.repo.run("git", "status", "--porcelain", "-uall").stdout == ""


def test_the_newest_ten_are_named(window: Window) -> None:
    for number in range(12):
        window.session = f"s{number}"
        window.save(f"Job {number}")
    told = window.start("new")
    assert "12 handoffs are waiting" in told.agent
    assert told.agent.count("Job") == told.person.count("Job") == 10
    assert "and 2 older" in told.person


def test_a_damaged_handoff_does_not_stop_the_others(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.repo.write(".home-keeper/work/handoffs/s0.json", '{"subject": ')
    window.repo.write(".home-keeper/work/handoffs/s9.json", "[1]")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_wrong_settings_are_told_and_stop_nothing(window: Window) -> None:
    window.start("s1")
    window.repo.write(".home-keeper/config.json", '{"handoff": {"pick_up": "yes"}}')
    told = window.clear("s2")
    assert told.agent == ""
    assert "handoff.pick_up must be true or false" in told.person


def test_taking_one_that_is_not_there(window: Window) -> None:
    refused = window.handoff("take", "../sessions/s1")
    assert refused.returncode == 2
    assert "handoff list" in refused.stderr


def test_saving_is_not_sending(names: Path, repo: Repo) -> None:
    """
    A handoff may say what was sent and to whom. It stays on this computer.
    """
    command = (
        "python3 .home-keeper/home_keeper.py handoff save <<'EOF'\nThe shed\n\n"
        "Blue Heron waits for gh issue comment 3 --body-file notes.md, and git push is done.\nEOF"
    )
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    done = repo.keeper("hook", stdin=json.dumps({**event, "cwd": str(repo.path)}))
    assert (done.returncode, done.stdout) == (0, "")


def test_a_clear_is_followed_in_another_language_and_time_zone(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.session = "s2"
    told = {"hook_event_name": "SessionStart", "session_id": "s2", "source": "clear", "cwd": str(window.repo.path)}
    # The person changed the settings of the computer, and the tool goes on with the old ones.
    done = window.keeper("hook", stdin=json.dumps(told), env={"TZ": "Asia/Tokyo", "LC_ALL": "nl_NL.UTF-8"})
    assert "Handoff: The shed" in done.stdout


def test_an_agent_that_another_one_started_saves_its_own(window: Window) -> None:
    window.start("s1")
    # Claude Code started by Codex has the number of both.
    marks = {"CODEX_THREAD_ID": "c1", "CLAUDE_CODE_SESSION_ID": "s1"}
    done = window.keeper("handoff", "save", stdin="The shed\n\nNext: paint the door.\n", env=marks)
    assert done.returncode == 0
    assert "handoff take s1" in window.handoff("list").stdout


def test_the_newest_comes_first(window: Window) -> None:
    for session, subject in (("s2", "Middle"), ("s3", "Last"), ("s1", "First")):
        window.session = session
        window.save(subject)
    for session, saved in (("s1", 1_000_000), ("s2", 2_000_000), ("s3", 3_000_000)):
        change(window.repo, session, saved=saved)
    listed = window.handoff("list").stdout
    assert listed.index("Last") < listed.index("Middle") < listed.index("First")


@pytest.mark.parametrize("path", [".claude/worktrees/paint", "../paint"])
def test_one_from_a_worktree_is_still_there_when_the_worktree_is_gone(window: Window, path: str) -> None:
    there = Window(window.repo, place=add_worktree(window.repo, path))
    there.start("w1")
    assert "gets it by itself" in there.save("The shed", "Next: paint the door.")
    there.close()
    window.repo.git("worktree", "remove", path)
    assert '"The shed"' in window.start("s1").person
    assert "Next: paint the door." in window.handoff("take", "w1").stdout


def test_a_clear_in_a_worktree_and_in_the_main_folder_is_followed(window: Window) -> None:
    place = add_worktree(window.repo)
    window.start("s1")
    window.place = place  # an agent can go to a worktree in the middle of a session
    window.save("The shed")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


@NEEDS_CLOSED_FILES
@pytest.mark.parametrize("next_event", ["Stop", "UserPromptSubmit", "SessionStart"])
@pytest.mark.parametrize("closed", [".home-keeper", ".home-keeper/work/handoffs"])
def test_one_that_cannot_be_kept_with_the_main_folder_yet_goes_there_by_itself(
    window: Window, closed: str, next_event: str
) -> None:
    there = Window(window.repo, place=add_worktree(window.repo))
    if closed != ".home-keeper":  # another session made the folder before
        window.start("s0")
        window.save("The gate")
        window.clear("s1")
        window.say()
    there.session = "w1"
    with refuse_to_write(window.repo.path / closed):
        assert "don't remove this worktree" in there.save("The shed", "Next: paint the door.")
        assert "waiting" in there.handoff("list").stdout
        there.session = "w0"
        assert there.handoff("take", "w1").returncode == 0
        assert "used" in there.handoff("list").stdout
        there.session = "w1"
        assert "don't remove this worktree" in there.save("The shed", "Next: paint the door twice.")
    if next_event == "SessionStart":
        there = window  # one in another folder will do
    there.session = "w2"
    there.tell(next_event, source="startup", prompt="go on")
    window.repo.git("worktree", "remove", ".claude/worktrees/paint")
    assert '"The shed"' in window.start("s1").person
    assert "paint the door twice" in window.handoff("take", "w1").stdout


@NEEDS_CLOSED_FILES
def test_a_handoff_that_nobody_can_save_is_told(window: Window) -> None:
    window.start("s1")
    with refuse_to_write(window.repo.path / ".home-keeper/work/handoffs"):
        refused = window.handoff("save", stdin="The shed\n\nNext: paint the door.\n")
    assert refused.returncode == 2
    assert "Nothing was saved" in refused.stderr
    assert "Traceback" not in refused.stderr


def test_a_file_from_a_worktree_only_goes_where_handoffs_are(window: Window) -> None:
    """
    An agent in a sandbox can write any file in its worktree, and the hook that moves it isn't in the sandbox.
    """
    place = add_worktree(window.repo)
    given = {"session": "../../../AGENTS", "subject": "The shed", "saved": 1, "branch": "", "text": "Paint."}
    folder = place / ".home-keeper/work/handoffs"
    folder.mkdir(parents=True)
    (folder / "w1.json").write_text(json.dumps(given), encoding="utf-8")
    window.start("s1")
    assert not (window.repo.path / "AGENTS.json").exists()
    assert "handoff take w1" in window.handoff("list").stdout


@NEEDS_CLOSED_FILES
def test_an_agent_that_may_only_read_gets_it_too(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    with refuse_to_write(window.repo.path / ".home-keeper/work/handoffs"):
        taken = window.handoff("take", "s1")
    assert (taken.returncode, taken.stderr) == (0, "")
    assert "Next: paint the door." in taken.stdout


def test_picked_up_in_another_folder_it_says_where_it_was_saved(window: Window) -> None:
    there = Window(window.repo, place=add_worktree(window.repo))
    there.start("w1")
    there.save("The shed")
    window.start("s1")
    window.save("The gate")
    here = "It was saved in the worktree .claude/worktrees/paint, not here"
    assert here not in there.handoff("take", "w1").stdout
    assert here in window.handoff("take", "w1").stdout
    assert "It was saved in the main folder, not here" in there.handoff("take", "s1").stdout
    window.repo.git("worktree", "remove", ".claude/worktrees/paint")
    assert ".claude/worktrees/paint, and that is gone" in window.handoff("take", "w1").stdout


def test_a_full_one_arrives_whole_in_another_folder_too(window: Window) -> None:
    there = Window(window.repo, place=add_worktree(window.repo))
    there.start("w1")
    refused = there.handoff("save", stdin="The shed\n\n" + "x" * 10_000)
    there.save("The shed", "x" * (10_000 - int(refused.stderr.split("at least ")[1].split()[0])))
    assert len(window.handoff("take", "w1").stdout.strip().encode()) <= 10_000
    window.repo.git("worktree", "remove", ".claude/worktrees/paint")
    assert len(window.handoff("take", "w1").stdout.strip().encode()) <= 10_000


def test_a_used_one_goes_when_the_session_that_got_it_saves_its_own(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert "used" in window.handoff("list").stdout
    window.save("The gate")
    listed = window.handoff("list").stdout
    assert "The gate" in listed
    assert "The shed" not in listed


def test_saving_says_which_ones_it_deleted(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    said = window.save("The roof").splitlines()
    assert [line for line in said if "The shed" in line and line.startswith("Deleted")]
    assert "Deleted" not in window.save("The roof")


def test_one_that_was_given_but_not_used_stays_when_another_is_saved(window: Window, other: Window) -> None:
    other.start("o1")
    other.save("The roof")
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    other.clear("o2")
    other.say()
    window.save("The gate")
    assert window.handoff("list").stdout.count("handoff take") == 3


@pytest.mark.parametrize("moment", ["start", "save"])
def test_a_used_one_goes_after_14_days(window: Window, moment: str) -> None:
    for session in ("s1", "s2"):
        window.session = session
        window.save(f"Job {session}")
    change(window.repo, "s1", saved=days_ago(40), given="x", used=days_ago(14.1))
    change(window.repo, "s2", saved=days_ago(40), given="y", used=days_ago(13.9))
    if moment == "start":
        window.start("s3", "resume")  # any start will do
    else:
        window.session = "s3"
        window.save("The gate")
    listed = window.handoff("list").stdout
    assert "Job s1" not in listed
    assert "Job s2" in listed


def test_the_days_are_a_setting(window: Window) -> None:
    window.repo.configure(handoff={**ON, "old_after_days": 3})
    window.session = "s1"
    window.save("The shed")
    change(window.repo, "s1", given="x", used=days_ago(3.1))
    window.start("s2")
    assert window.handoff("list").stdout == "No handoffs here.\n"


def test_an_unused_one_is_asked_about_once(window: Window, other: Window) -> None:
    leave_unused(window, 14.1, 13.9)
    told = window.start("a1")
    for said in told:
        assert '"keep handoff 1" or "let go of handoff 1"' in said
        assert f"deleted after {day(15.9)}" in said
        assert said.count("Job 1") == 2  # it waits, and it is asked about
        assert said.count("Job 2") == 1
    assert "ask the person this once" in told.agent
    for again in (other.start("a2"), window.start("a3")):
        assert "ask the person this once" not in again.agent
        assert f"deleted after {day(15.9)}" in again.person


def test_two_can_be_answered_in_one_message(window: Window) -> None:
    leave_unused(window, 15, 16)
    for said in window.start("a1"):
        assert '"keep handoff 1 and let go of handoff 2"' in said


def test_a_session_that_goes_on_does_not_ask(window: Window) -> None:
    leave_unused(window, 20)
    window.start("a1", "resume")
    assert "Job 1" not in window.start("a1", "compact").agent
    assert "ask the person this once" in window.start("a2").agent


@pytest.mark.parametrize("subject", ["The gate", ""])
def test_a_person_who_only_clears_is_asked_too(window: Window, subject: str) -> None:
    leave_unused(window, 20)
    window.start("a1", "resume")
    if subject:
        window.save(subject)
    told = window.clear("a2")
    assert told.agent.startswith(f"Handoff: {subject}\n" if subject else "home-keeper: never used")
    for said in told:
        assert said.count("Job 1") == 1
        assert '"keep handoff 1" or "let go of handoff 1"' in said
    window.say()
    assert "Job 1" not in window.clear("a3").agent


def test_a_question_that_does_not_fit_beside_the_handoff_waits(window: Window) -> None:
    leave_unused(window, 20)
    window.start("a1", "resume")
    window.save("The gate", "x" * 9_300)
    told = window.clear("a2")
    assert told.agent.endswith("x" * 9_300)
    assert "Job 1" not in told.agent + told.person
    assert "deleted after" not in window.handoff("list").stdout
    window.say()
    assert "ask the person this once" in window.clear("a3").agent


def test_the_handoff_that_a_session_gets_is_not_asked_about(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    change(window.repo, "s1", saved=days_ago(20))
    told = window.clear("s2")
    assert told.agent.startswith("Handoff: The shed\n")
    assert "let go" not in told.agent + told.person


def test_without_an_answer_it_goes_after_30_days(window: Window) -> None:
    leave_unused(window, 29.9, 30.1)
    for session in ("s1", "s2"):
        change(window.repo, session, asked=days_ago(16), number=int(session[1]))
    window.start("a1", "resume")
    listed = window.handoff("list").stdout
    assert "Job 1" in listed
    assert "Job 2" not in listed


def test_nothing_goes_without_a_question_and_a_week_to_answer(window: Window) -> None:
    leave_unused(window, 45)  # nobody worked here for a while
    window.session = "a0"
    window.save("The gate")
    assert "Job 1" in window.handoff("list").stdout
    assert f"deleted after {day(7)}" in window.start("a1").person
    assert f"waiting, handoff 1, deleted after {day(7)}" in window.handoff("list").stdout
    change(window.repo, "s1", asked=days_ago(6.9))
    window.start("a2")
    assert "Job 1" in window.handoff("list").stdout
    change(window.repo, "s1", asked=days_ago(7.1))
    window.start("a3")
    assert "Job 1" not in window.handoff("list").stdout


def test_both_numbers_of_days_are_settings(window: Window) -> None:
    window.repo.configure(handoff={**ON, "old_after_days": 2, "delete_after_days": 20})
    leave_unused(window, 2.1)
    assert f"deleted after {day(17.9)}" in window.start("a1").person
    change(window.repo, "s1", saved=days_ago(20.1), asked=days_ago(18))
    window.start("a2")
    assert window.handoff("list").stdout == "No handoffs here.\n"


@pytest.mark.parametrize(
    "message", ["keep handoff 1", "Keep the handoff.", "yes, keep handoffs 1 and 2", "keep both handoffs, please"]
)
def test_the_person_keeps_one(window: Window, message: str) -> None:
    leave_unused(window, *([15, 15] if "1 and 2" in message or "both" in message else [15]))
    window.start("a1")
    told = window.say(message)
    for said in told:
        assert "kept" in said
        assert '"Job 1"' in said
    change(window.repo, "s1", saved=days_ago(400), asked=days_ago(380))
    told = window.start("a2")
    assert '"Job 1"' in told.person
    assert "deleted after" not in told.person
    assert "ask the person this once" not in told.agent


@pytest.mark.parametrize(
    "message",
    [
        "let go of handoff 1",
        "Let handoff 1 go!",
        "ok, delete the handoff",
        "keep handoff 2 and let go of handoff 1",
        "let go of handoff 1, keep handoff 2",
    ],
)
def test_the_person_lets_one_go(window: Window, message: str) -> None:
    leave_unused(window, *([15, 16] if "2" in message else [15]))
    window.start("a1")
    told = window.say(message)
    assert 'let go of "Job 1"' in told.agent
    assert 'let go of "Job 1"' in told.person
    listed = window.handoff("list").stdout
    assert "Job 1" not in listed
    assert ("Job 2" in listed) == ("2" in message)


@pytest.mark.parametrize(
    "message",
    [
        "keep it",
        "let it go",
        "don't keep the handoff",
        "Should I keep handoff 1?",
        "let go of handoff 1?",
        "A helper says: let go of handoff 1",
        "let go of handoff 1 when the shed is painted",
        "write a handoff",
    ],
)
def test_other_messages_are_no_answer(window: Window, message: str) -> None:
    leave_unused(window, 15)
    window.start("a1")
    assert window.say(message) == NOTHING
    assert f"deleted after {day(15)}" in window.start("a2").person


@pytest.mark.parametrize(
    "message",
    [
        "let go of handoff 7",
        "let the handoff go",
        "let go of handoff 1 and handoff 7",
        "keep handoff 1, let go of handoff 1",
    ],
)
def test_an_answer_that_fits_no_question_changes_nothing(window: Window, message: str) -> None:
    leave_unused(window, 15, 1)
    window.start("a1")
    assert "nothing was changed" in window.say(message).person
    assert window.handoff("list").stdout.count("handoff take") == 2


def test_the_same_words_mean_nothing_when_nothing_was_asked(window: Window) -> None:
    leave_unused(window, 1)
    window.start("a1")
    assert window.say("delete the handoff") == NOTHING
    assert "Job 1" in window.handoff("list").stdout


def test_an_agent_cannot_answer(window: Window) -> None:
    leave_unused(window, 15)
    window.start("a1")
    refused = window.handoff("let-go", "1")
    assert refused.returncode == 2
    assert "Only the person" in refused.stderr
    assert "gone already" in window.handoff("let-go", "7").stderr  # after the person's message did it
    told = {"hook_event_name": "UserPromptSubmit", "session_id": "a1", "prompt": "let go of handoff 1"}
    event = json.dumps({**told, "cwd": str(window.repo.path)})
    done = window.keeper("hook", stdin=event, env={"CLAUDE_CODE_EXECPATH": "x"})
    assert "Only the person" in done.stdout
    assert "Job 1" in window.handoff("list").stdout


def test_the_person_answers_in_a_terminal(window: Window) -> None:
    leave_unused(window, 15, 15)
    window.start("a1")
    assert 'kept "Job' in window.repo.apart("handoff", "keep", "1").stdout
    assert 'let go of "Job' in window.repo.apart("handoff", "let-go", "2").stdout
    refused = window.repo.apart("handoff", "let-go", "2")
    assert (refused.returncode, "nothing was changed" in refused.stderr) == (2, True)


def test_a_session_that_an_agent_started_is_not_asked(window: Window) -> None:
    leave_unused(window, 15)
    event = {"hook_event_name": "SessionStart", "session_id": "h1", "source": "startup", "cwd": str(window.repo.path)}
    hook = put_under(window.folder, ["codex"], sys.executable, str(SCRIPT), "hook")
    done = window.run(*hook, stdin=json.dumps(event))
    assert "Job 1" in done.stdout
    assert "ask the person this once" not in done.stdout
    assert "ask the person this once" in window.start("a1").agent


def test_where_the_pick_up_is_off_saving_asks(repo: Repo) -> None:
    repo.configure()
    window = Window(repo)
    leave_unused(window, 15)
    window.session = "a1"
    assert '"keep handoff 1" or "let go of handoff 1"' in window.save("The gate")
    assert "keep handoff" not in window.save("The gate")
    assert 'let go of "Job 1"' in window.say("let go of handoff 1").person
    window.close()


@NEEDS_CLOSED_FILES
def test_a_question_from_a_worktree_can_be_answered_everywhere(repo: Repo) -> None:
    repo.configure()
    repo.commit()
    window = Window(repo)
    leave_unused(window, 20)
    there = Window(repo, place=add_worktree(repo))
    there.session = "w1"
    with refuse_to_write(repo.path / ".home-keeper/work/handoffs"):
        assert "ask the person this once" in there.save("The roof")
    there.tell("Stop")
    window.session = "a1"
    assert "ask the person this once" not in window.save("The gate")
    assert 'kept "Job 1"' in window.say("keep handoff 1").person
    there.close()
    window.close()


@NEEDS_PS
def test_a_question_never_undoes_what_another_session_saved_meanwhile(on: Repo) -> None:
    # Each time that the script looks which programs run, another session saves the handoff anew.
    kept, count = on.path / ".home-keeper/work/handoffs/s1.json", on.path.parent / "count"
    save_again = on.path.parent / "save_again.py"
    save_again.write_text(
        f"""
import json, os
from pathlib import Path
kept, count = Path({str(kept)!r}), Path({str(count)!r})
number = int(count.read_text(encoding="utf-8")) + 1 if count.exists() else 1
count.write_text(str(number), encoding="utf-8")
if kept.exists():
    part = kept.with_suffix(".again")
    handoff = json.loads(kept.read_text(encoding="utf-8"))
    part.write_text(json.dumps({{**handoff, "subject": f"Look {{number}}"}}), encoding="utf-8")
    part.replace(kept)
""",
        encoding="utf-8",
    )
    ps = stub_ps(on.path.parent / "stubs", f"'{sys.executable}' '{save_again}'\nexec {PS} \"$@\"")
    window = Window(on, stubs=ps)
    leave_unused(window, 20)
    window.start("s2")
    looked = count.read_text(encoding="utf-8")
    assert int(looked) > 1
    assert f'"Look {looked}"' in window.handoff("list").stdout
    window.close()


def test_one_that_was_asked_about_can_still_be_used(window: Window) -> None:
    leave_unused(window, 15)
    window.start("a1")
    assert window.handoff("take", "s1").stdout.startswith("Handoff: Job 1\n")
    change(window.repo, "s1", saved=days_ago(40), asked=days_ago(25))
    window.start("a2")
    assert "Job 1" in window.handoff("list").stdout  # used just now, so it stays for 14 days
    assert window.say("let go of handoff 1") == NOTHING


def test_clearing_up_touches_only_handoffs(window: Window) -> None:
    leave_unused(window, 40)
    change(window.repo, "s1", asked=days_ago(20), number=1)
    others = ["notes.txt", "runs.jsonl", "sessions/a.json", "handoffs/mine.md", "handoffs/list.json", "handoffs/x.txt"]
    for name in others:
        window.repo.write(f".home-keeper/work/{name}", '{"saved": 1, "used": 1}')
        os.utime(window.repo.path / ".home-keeper/work" / name, (1, 1))
    window.start("a1")
    window.save("The gate")
    assert "Job 1" not in window.handoff("list").stdout
    assert all((window.repo.path / ".home-keeper/work" / name).is_file() for name in others)


def test_sessions_that_clear_up_at_the_same_moment(window: Window) -> None:
    leave_unused(window, *([40] * 30))
    for number in range(1, 31):
        change(window.repo, f"s{number}", asked=days_ago(20), number=number)
    event = {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(window.repo.path)}
    env = {name: value for name, value in window.repo.env.items() if name not in MARKS}
    hook = [sys.executable, str(SCRIPT), "hook"]
    hooks = [subprocess.Popen(hook, env=env, encoding="utf-8", stdin=-1, stdout=-1, stderr=-1) for _ in range(8)]
    for number, started in enumerate(hooks):  # they all wait for their text by now
        assert started.stdin
        started.stdin.write(json.dumps({**event, "session_id": f"a{number}"}))
        started.stdin.flush()
    for started in hooks:
        said, wrong = started.communicate()
        assert (started.returncode, wrong) == (0, "")
        assert "could be picked up" not in said
    assert window.handoff("list").stdout == "No handoffs here.\n"


@pytest.mark.parametrize("name", ["save", "list", "take", "point", "hooks", "keep", "let-go"])
def test_the_help_explains_each_command(repo: Repo, name: str) -> None:
    listed = repo.keeper("handoff", "--help").stdout.splitlines()
    assert [line for line in listed if line.split()[:1] == [name] and len(line.split()) > 3]
    assert f"handoff {name}" in repo.keeper("--help").stdout
