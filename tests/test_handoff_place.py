"""
An agent writes the text of a handoff in a file that the script names, and the script saves it from there.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS
from windows import Window, add_worktree, days_ago, refuse_to_write

TEXT = "The shed\n\nNext: paint the door.\n"


@pytest.fixture
def window(repo: Repo) -> Iterator[Window]:
    repo.configure(handoff={"pick_up": True})
    repo.commit()
    opened = Window(repo)
    opened.start("s1")
    yield opened
    opened.close()


def ask_place(window: Window) -> Path:
    """
    The file that the script names, as an agent reads it from the answer.
    """
    done = window.handoff("place")
    assert (done.returncode, done.stderr) == (0, "")
    [place] = [line for line in done.stdout.splitlines() if line.endswith(".txt")]
    return Path(place)


def test_a_text_in_the_named_file_is_saved_and_the_file_goes(window: Window) -> None:
    place = ask_place(window)
    assert not place.exists()  # a tool that writes files can refuse one that is there and that it never read
    place.write_text(TEXT, encoding="utf-8")
    saved = window.handoff("save", "--from-place")
    assert (saved.returncode, saved.stderr) == (0, "")
    assert 'Saved the handoff "The shed"' in saved.stdout
    assert not place.exists()
    told = window.clear("s2").agent
    assert told.startswith("Handoff: The shed\n")
    assert told.endswith("Next: paint the door.")


def refuse(window: Window) -> str:
    """
    Why the text in the place can't be saved, after a look that nothing was.
    """
    done = window.handoff("save", "--from-place")
    assert (done.returncode, done.stdout) == (2, "")
    assert "Nothing was saved" in done.stderr
    assert "Traceback" not in done.stderr
    assert window.handoff("list").stdout == "No handoffs here.\n"
    return done.stderr


@pytest.mark.parametrize(
    ("given", "why"),
    [
        ("Only a subject\n", "needs a first line"),
        (f"{'x' * 101}\n\ntext\n", "has 101 letters"),
        (f"The shed\n\n{'x' * 10_000}\n", "Take out at least"),
    ],
)
def test_a_refused_text_stays_and_can_be_changed(window: Window, given: str, why: str) -> None:
    place = ask_place(window)
    place.write_text(given, encoding="utf-8")
    refused = refuse(window)
    assert why in refused
    assert str(place) in refused
    assert place.read_text(encoding="utf-8") == given
    place.write_text(TEXT, encoding="utf-8")
    assert "Saved" in window.handoff("save", "--from-place").stdout


@pytest.mark.parametrize("given", [TEXT.encode("utf-16"), TEXT.encode("utf-16-le"), b"\x89PNG\r\n\x1a\n\0\0\n\nx"])
def test_a_file_that_is_no_text_is_refused_and_stays(window: Window, given: bytes) -> None:
    """
    An older PowerShell writes UTF-16, which would arrive as signs that nobody can read.
    """
    place = ask_place(window)
    place.write_bytes(given)
    assert "UTF-8" in refuse(window)
    assert place.read_bytes() == given


def test_a_text_as_windows_writes_it(window: Window) -> None:
    ask_place(window).write_bytes(b"\xef\xbb\xbfThe caf\xc3\xa9\r\n\r\nNext: paint.\r\nThen rest.\r\n")
    assert 'Saved the handoff "The caf\u00e9"' in window.handoff("save", "--from-place").stdout
    assert window.clear("s2").agent.endswith("Next: paint.\nThen rest.")


def test_without_a_text_it_says_where_that_belongs(window: Window) -> None:
    refused = refuse(window)  # it never asked for the place either
    assert str(ask_place(window)) in refused
    assert "no text" in refuse(window)


@NEEDS_LINKS
@pytest.mark.parametrize("link", [os.symlink, os.link])
def test_a_link_to_another_file_is_refused_and_only_the_link_makes_room(
    window: Window, tmp_path: Path, link: Callable[[Path, Path], None]
) -> None:
    place, secret = ask_place(window), tmp_path / "secret.txt"
    secret.write_text(TEXT, encoding="utf-8")
    link(secret, place)
    assert "link" in refuse(window)
    assert window.handoff("place").returncode == 0
    assert not place.exists()
    assert secret.read_text(encoding="utf-8") == TEXT


@NEEDS_LINKS
def test_a_link_to_another_folder_is_refused_and_nothing_in_there_goes(window: Window, tmp_path: Path) -> None:
    place, other = ask_place(window), tmp_path / "other"
    other.mkdir()
    (other / place.name).write_text(TEXT, encoding="utf-8")
    place.parent.rmdir()
    place.parent.symlink_to(other, target_is_directory=True)
    assert "link" in refuse(window)
    assert window.handoff("place").returncode == 2
    assert (other / place.name).read_text(encoding="utf-8") == TEXT


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="No pipes with a name here, so nothing is left open")
def test_a_pipe_in_its_place_is_never_waited_for(window: Window) -> None:
    os.mkfifo(ask_place(window))
    assert "no text" in refuse(window)


def test_a_text_that_was_left_behind_makes_room_for_a_new_one(window: Window) -> None:
    place = ask_place(window)
    place.write_text("Old work\n\nNext: nothing any more.\n", encoding="utf-8")
    asked = window.handoff("place").stdout
    assert "never saved" in asked
    assert "no text" in refuse(window)
    assert "never saved" not in window.handoff("place").stdout


def test_a_text_given_directly_also_empties_the_place(window: Window) -> None:
    ask_place(window).write_text("Old work\n\nNext: nothing any more.\n", encoding="utf-8")
    assert 'Saved the handoff "The shed"' in window.save("The shed")
    done = window.handoff("save", "--from-place")
    assert (done.returncode, done.stdout) == (2, "")
    assert '"The shed"' in window.handoff("list").stdout


def test_a_text_of_a_day_ago_is_not_taken(window: Window) -> None:
    place = ask_place(window)
    place.write_text(TEXT, encoding="utf-8")
    os.utime(place, (days_ago(1.1), days_ago(1.1)))
    assert f"The text in {place} was more than a day old" in refuse(window)
    assert not place.exists()


def test_a_text_of_a_day_ago_that_makes_room_is_named(window: Window) -> None:
    place = ask_place(window)
    place.write_text(TEXT, encoding="utf-8")
    os.utime(place, (days_ago(1.1), days_ago(1.1)))
    assert "never saved was still there" in window.handoff("place").stdout


def test_what_other_sessions_left_behind_does_not_pile_up(window: Window) -> None:
    left = {}
    for session, age in (("o1", 1.1), ("o2", 0.9)):
        window.session = session
        left[session] = ask_place(window)
        left[session].write_text(TEXT, encoding="utf-8")
        os.utime(left[session], (days_ago(age), days_ago(age)))
    window.session = "s1"
    ask_place(window)
    assert not left["o1"].exists()
    assert left["o2"].exists()  # that session can still be at work


def test_each_session_and_each_worktree_has_a_place_of_its_own(window: Window) -> None:
    there = Window(window.repo, place=add_worktree(window.repo))
    there.session = "w1"
    places = [ask_place(window), ask_place(there)]
    window.clear("s2")
    places.append(ask_place(window))
    window.place = there.place  # an agent can go to a worktree in the middle of a session
    places.append(ask_place(window))
    assert len(set(places)) == 4
    for number, place in enumerate(places):
        place.write_text(f"Job {number}\n\nNext: paint.\n", encoding="utf-8")
    assert '"Job 1"' in there.handoff("save", "--from-place").stdout
    assert '"Job 3"' in window.handoff("save", "--from-place").stdout
    window.place = window.repo.path
    assert '"Job 2"' in window.handoff("save", "--from-place").stdout
    assert places[0].exists()  # of the session before the clear, which can be opened again
    there.close()


def test_git_does_not_see_the_text(window: Window) -> None:
    there = Window(window.repo, place=add_worktree(window.repo, "../paint"))
    there.session = "w1"
    for one in (window, there):
        ask_place(one).write_text(TEXT, encoding="utf-8")
        assert one.run("git", "status", "--porcelain", "-uall", folder=one.place).stdout == ""
    there.close()


def test_only_an_agent_has_a_place(repo: Repo) -> None:
    for command in (["place"], ["save", "--from-place"]):
        refused = repo.apart("handoff", *command)
        assert refused.returncode == 2
        assert "Only an agent" in refused.stderr


@NEEDS_CLOSED_FILES
def test_a_sandbox_that_closes_the_main_folder_leaves_the_place_open(window: Window) -> None:
    there = Window(window.repo, place=add_worktree(window.repo))
    there.session = "w1"
    with refuse_to_write(window.repo.path / ".home-keeper"):
        ask_place(there).write_text(TEXT, encoding="utf-8")
        assert "Saved" in there.handoff("save", "--from-place").stdout
    there.close()


@NEEDS_CLOSED_FILES
def test_a_folder_that_cannot_be_written_to_is_told(window: Window) -> None:
    place = ask_place(window)
    place.write_text(TEXT, encoding="utf-8")
    with refuse_to_write(place.parent):
        asked = window.handoff("place")
    assert (asked.returncode, asked.stdout) == (2, "")
    assert "Traceback" not in asked.stderr
    assert "standard input" in asked.stderr


@NEEDS_CLOSED_FILES
def test_a_text_that_cannot_be_removed_after_saving_is_told(window: Window) -> None:
    place = ask_place(window)
    place.write_text(TEXT, encoding="utf-8")
    with refuse_to_write(place.parent):
        saved = window.handoff("save", "--from-place")
    assert (saved.returncode, saved.stderr) == (0, "")
    assert "Saved" in saved.stdout
    assert "couldn't be removed" in saved.stdout
    assert str(place) in saved.stdout


@NEEDS_CLOSED_FILES
def test_a_handoff_that_cannot_be_kept_leaves_the_text(window: Window) -> None:
    place = ask_place(window)
    place.write_text(TEXT, encoding="utf-8")
    with refuse_to_write(window.repo.path / ".home-keeper/work/handoffs"):
        assert str(place) in refuse(window)
    assert "Saved" in window.handoff("save", "--from-place").stdout


@NEEDS_LINKS
def test_a_text_given_directly_needs_no_place(window: Window, tmp_path: Path) -> None:
    place = ask_place(window)
    (tmp_path / place.name).write_text(TEXT, encoding="utf-8")
    place.parent.rmdir()
    place.parent.symlink_to(tmp_path, target_is_directory=True)
    assert "couldn't" not in window.save("The shed")
    assert (tmp_path / place.name).exists()
