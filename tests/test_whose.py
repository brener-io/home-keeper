"""
Whose file it is: what each of several sessions in one project hears, and what an agent wrote outside the project.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_PS, stub_ps
from stand_in import StandIn
from windows import Told, Window, add_worktree

Open = Callable[..., "Talk"]
# The others run in both.
IN_CLAUDE_CODE = pytest.mark.parametrize("open_window", ["claude"], indirect=True)
IN_CODEX = pytest.mark.parametrize("open_window", ["codex"], indirect=True)


class Talk(Window):
    """
    A window in which a person and an agent work, with the sweep on.
    """

    def ask(self, message: str = "go on") -> str:
        return self.say(message).agent

    def finish(self) -> Told:
        return self.tell("Stop")

    def write(self, path: str | Path, text: str = "x\n", **more: object) -> None:
        """
        The agent writes a file with its own tool.
        """
        file = self.repo.path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode())
        if self.tool == "claude":
            given, name = {"file_path": str(file), "content": text}, "Write"
        else:
            added = "".join(f"+{line}\n" for line in text.splitlines())
            given, name = {"command": f"*** Begin Patch\n*** Add File: {path}\n{added}*** End Patch"}, "apply_patch"
        self.tell("PostToolUse", tool_name=name, tool_input=given, tool_response={}, **more)


@pytest.fixture
def swept(repo: Repo, models: StandIn) -> Repo:
    repo.configure(mode="warn", sweep={"after_reply": True})
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel here.\n")
    repo.commit()
    return repo


@pytest.fixture(params=["claude", "codex"])
def open_window(request: pytest.FixtureRequest, swept: Repo, models: StandIn) -> Iterator[Open]:
    """
    Opens a window with a session in it.
    """
    opened: list[Talk] = []

    def open_one(session: str, place: Path | None = None) -> Talk:
        talk = Talk(swept, request.param, models.folder, place)
        talk.session = session
        opened.append(talk)
        return talk

    yield open_one
    for talk in opened:
        talk.close()


def find(file: str, kind: str = "not-needed", words: str = "x") -> tuple[str, dict[str, str]]:
    return f'path="{file}"', {"file": file, "kind": kind, "words": words, "why": "Because."}


# Several sessions


def test_each_session_hears_only_about_its_own_files(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.py"), find("yours.py"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.write("mine.py")
    yours.write("yours.py")
    mine.finish()  # its sweep reads both files
    yours.finish()
    told = yours.ask()
    assert "yours.py may be a leftover" in told
    assert "mine.py" not in told
    told = mine.ask()
    assert "mine.py may be a leftover" in told
    assert "yours.py" not in told
    assert (mine.ask(), yours.ask()) == ("", "")


def test_a_file_that_a_command_made_is_for_the_session_that_had_it_read(open_window: Open, models: StandIn) -> None:
    models.behave(find("made.py"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.repo.write("made.py", "x\n")
    mine.finish()
    yours.finish()
    assert yours.ask() == ""
    assert "made.py may be a leftover" in mine.ask()


def test_what_two_sessions_wrote_is_said_once_to_the_first_that_goes_on(open_window: Open, models: StandIn) -> None:
    models.behave(find("both.py"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.write("both.py", "x\n")
    yours.write("both.py", "x\nx\n")
    mine.finish()
    assert "both.py may be a leftover" in yours.ask()
    assert mine.ask() == ""


def test_when_its_window_is_closed_the_next_session_hears_it(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.py"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.write("mine.py")
    mine.finish()
    assert yours.ask() == ""
    mine.close()
    assert "mine.py may be a leftover" in yours.ask()


@IN_CLAUDE_CODE
def test_after_a_clear_the_new_session_hears_it(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.py"))
    window = open_window("s1")
    window.ask()
    window.write("mine.py")
    window.finish()
    window.session = "s2"
    assert "mine.py may be a leftover" in window.ask()


@IN_CODEX
def test_a_program_can_have_two_sessions_open(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.py"))
    app = open_window("s1")
    app.ask()
    app.write("mine.py")
    app.finish()
    app.session = "s2"
    assert app.ask() == ""
    be_quiet(app.repo, "s1", minutes=61)
    assert "mine.py may be a leftover" in app.ask()


def be_quiet(repo: Repo, session: str, minutes: int) -> None:
    long_ago = time.time() - minutes * 60
    os.utime(repo.path / f".home-keeper/work/sessions/{session}.seen", (long_ago, long_ago))


def test_what_a_helper_wrote_is_for_the_session_that_started_it(open_window: Open, models: StandIn) -> None:
    models.behave(find("helped.py"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.write("helped.py", agent_id="a1", agent_type="general-purpose")
    yours.finish()  # its sweep is the one that reads it
    assert yours.ask() == ""
    assert "helped.py may be a leftover" in mine.ask()


@IN_CODEX
def test_a_session_at_work_is_open_however_long_ago_its_message_was(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.py"))
    app = open_window("s1")
    app.ask()
    app.session = "s2"
    app.ask()
    be_quiet(app.repo, "s1", minutes=61)
    app.session = "s1"
    app.write("mine.py")
    app.session = "s2"
    app.finish()  # its sweep is the one that reads it
    assert app.ask() == ""


# Something private


def test_something_private_is_told_in_the_session_that_wrote_it(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.md", "private"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.write("mine.md")
    yours.finish()
    assert yours.ask() == ""
    assert "finding 1: mine.md, line 1, may hold something private" in mine.ask()


def test_something_private_is_heard_when_its_session_is_gone(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.md", "private"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.repo.write("mine.md", "x\n")
    mine.finish()
    assert yours.ask() == ""
    mine.close()
    assert "finding 1: mine.md, line 1, may hold something private" in yours.ask()


@IN_CLAUDE_CODE
@pytest.mark.parametrize("went_on", [False, True])
def test_a_session_that_ended_before_it_went_on_never_heard_it(
    open_window: Open, models: StandIn, went_on: bool
) -> None:
    models.behave(find("mine.md", "private"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.write("mine.md")
    end = json.dumps({"hook_event_name": "Stop", "session_id": "s1", "cwd": str(mine.place)})
    woken = mine.keeper("hook", "--wake", stdin=end)
    assert woken.returncode == 2
    assert "mine.md, line 1, may hold something private" in woken.stderr
    assert yours.ask() == ""
    if went_on:
        mine.finish()
    mine.close()
    told = yours.ask()
    assert ("mine.md, line 1, may hold something private" in told) is not went_on
    assert yours.ask() == ""


def test_something_private_waits_an_hour_at_most_for_its_own_session(open_window: Open, models: StandIn) -> None:
    models.behave(find("mine.md", "private"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.write("mine.md")
    mine.finish()
    long_ago = time.time() - 61 * 60
    os.utime(mine.repo.path / ".home-keeper/work/private/1.json", (long_ago, long_ago))
    assert "finding 1: mine.md, line 1, may hold something private" in yours.ask()
    assert mine.ask() == ""


def test_what_a_commit_points_at_is_for_the_session_that_commits(open_window: Open, models: StandIn) -> None:
    models.behave(find("made.md"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.repo.configure(mode="warn", sweep={"at_commit": True})
    assert mine.repo.keeper("install", ".").returncode == 0
    mine.repo.commit()
    mine.ask()
    yours.ask()
    mine.repo.write("made.md", "x\n")  # by a command
    mine.repo.git("add", "-A")
    if mine.tool == "claude":
        done = mine.run("git", "commit", "-qm", "Add it", env={"CLAUDE_CODE_SESSION_ID": "s1"})
        assert done.returncode == 0, done.stderr
    else:
        mine.tell("PreToolUse", tool_name="Bash", tool_input={"command": "git commit -qm 'Add it'"})
    assert len(models.calls()) == 1
    assert yours.ask() == ""
    assert "made.md" in mine.ask()


@IN_CLAUDE_CODE
def test_each_session_hears_only_about_its_own_files_in_a_worktree(
    swept: Repo, open_window: Open, models: StandIn
) -> None:
    models.behave(find("mine.md"), find("yours.md"))
    place = add_worktree(swept)
    mine, yours = open_window("s1", place), open_window("s2", place)
    mine.ask()
    yours.ask()
    mine.write(place / "mine.md")
    yours.write(place / "yours.md")
    mine.finish()
    yours.finish()
    told = yours.ask()
    assert "yours.md" in told
    assert "mine.md" not in told
    assert "mine.md" in mine.ask()


@NEEDS_PS
@IN_CLAUDE_CODE
def test_where_programs_cant_be_listed_a_session_is_open_for_an_hour(open_window: Open, models: StandIn) -> None:
    stub_ps(models.folder, "exit 1")
    models.behave(find("mine.md"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.write("mine.md")
    mine.finish()
    assert yours.ask() == ""
    be_quiet(mine.repo, "s1", 61)
    assert "mine.md" in yours.ask()


@IN_CLAUDE_CODE
def test_what_waited_before_an_update_is_told(open_window: Open, swept: Repo) -> None:
    window = open_window("s1")
    window.ask()
    swept.write("old.md", "x\n")
    swept.write(".home-keeper/work/waiting/1.json", json.dumps([[["old.md", "not-needed", 1, 0]], ["A note."]]))
    told = window.ask()
    assert "old.md may be a leftover" in told
    assert "A note." in told


@IN_CLAUDE_CODE
def test_a_damaged_record_loses_nothing(open_window: Open, swept: Repo, models: StandIn) -> None:
    models.behave(find("mine.md"))
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    mine.write("mine.md")
    mine.finish()
    for end in ("files", "seen"):
        swept.write(f".home-keeper/work/sessions/s1.{end}", "{")
    assert "mine.md" in yours.ask()


# Lists of open work


@pytest.mark.parametrize("path", ["docs/ideas.md", "winter.txt", "kiln/later.py"])
def test_with_a_tracker_open_work_gets_the_suggestion_to_use_tickets(
    open_window: Open, models: StandIn, path: str
) -> None:
    models.behave(find(path, "task-list"))
    window = open_window("s1")
    window.repo.git("remote", "add", "origin", "https://me:made-up@git.example/me/kiln.git")
    window.ask()
    window.write(path)
    window.finish()
    told = window.ask()
    assert f"{path} reads like a list of open work or ideas" in told
    assert "also if they wanted the list" in told
    assert "a ticket for each point that still counts" in told
    assert "made-up" not in told  # an address can have a password in it


@IN_CLAUDE_CODE
def test_the_project_can_say_where_its_tickets_are(open_window: Open, models: StandIn) -> None:
    models.behave(find("later.md", "task-list"))
    window = open_window("s1")
    window.repo.write("docs/agents/issue-tracker.md", "Tickets are files.\n")
    window.ask()
    window.write("later.md")
    window.finish()
    told = window.ask()
    assert "a ticket for each point that still counts" in told
    assert "as docs/agents/issue-tracker.md says" in told


@IN_CLAUDE_CODE
@pytest.mark.parametrize("address", ["", "../kiln.git", "/srv/kiln.git", "file:///srv/kiln.git"])
def test_without_a_tracker_the_person_is_asked_before_a_new_kind_of_file(
    open_window: Open, models: StandIn, address: str
) -> None:
    models.behave(find("later.md", "task-list"))
    window = open_window("s1")
    if address:
        window.repo.git("remote", "add", "origin", address)
    window.ask()
    window.write("later.md")
    window.finish()
    told = window.ask()
    assert "ticket" not in told
    assert "one short list, docs/ideas.md. That is a new kind of file here, so your question says so" in told
    assert "also if they wanted the list" in told
    assert "before their yes" in told


@IN_CLAUDE_CODE
@pytest.mark.parametrize(
    ("kept", "text"),
    [
        ("AGENTS.md", "Ideas and work to do go in `notes/someday.md`. Ask before adding any other new kind of note.\n"),
        (".home-keeper/config.json", '{"mode": "warn", "sweep": {"after_reply": true}, "limits": {"%s": 400}}'),
    ],
)
def test_without_a_tracker_open_work_goes_in_the_list_there_is(
    open_window: Open, models: StandIn, kept: str, text: str
) -> None:
    models.behave(find("later.md", "task-list"), find("notes/someday.md", "task-list"), find("TODO.md", "task-list"))
    ideas = "notes/someday.md" if kept == "AGENTS.md" else "TODO.md"
    window = open_window("s1")
    window.repo.write(kept, text.replace("%s", ideas))
    window.repo.write(ideas, "# Ideas\n")
    window.ask()
    window.write("later.md")
    window.write(ideas, "# Ideas\nx\n")
    window.finish()
    told = window.ask()
    assert f"one short list, {ideas}." in told
    assert "new kind of file" not in told
    assert f"{ideas} reads like" not in told


@IN_CLAUDE_CODE
def test_an_agreed_list_of_ideas_is_left_alone_once_it_is_there(open_window: Open, models: StandIn) -> None:
    models.behave(find("docs/ideas.md", "task-list"))
    window = open_window("s1")
    window.ask()
    window.write("docs/ideas.md")
    window.finish()
    assert window.ask() == ""


@IN_CLAUDE_CODE
@pytest.mark.parametrize("path", ["specs/001-shelves/tasks.md", ".specify/memory/plan.md", ".scratch/shelves/01.md"])
def test_files_that_a_skill_set_keeps_are_left_alone(open_window: Open, models: StandIn, path: str) -> None:
    kinds = ("task-list", "not-needed", "wrong-place", "copy")
    models.behave(*(find(path, kind) for kind in kinds))
    window = open_window("s1")
    window.repo.write(".specify/init.json", "{}\n")
    window.ask()
    window.write(path)
    window.finish()
    assert window.ask() == ""


@IN_CLAUDE_CODE
def test_something_private_in_a_file_of_a_skill_set_is_told(open_window: Open, models: StandIn) -> None:
    models.behave(find("specs/001-shelves/spec.md", "private"))
    window = open_window("s1")
    window.repo.write(".specify/init.json", "{}\n")
    window.ask()
    window.write("specs/001-shelves/spec.md")
    window.finish()
    assert "specs/001-shelves/spec.md, line 1, may hold something private" in window.ask()


@IN_CLAUDE_CODE
def test_a_folder_of_specs_without_the_skill_set_is_like_any_other(open_window: Open, models: StandIn) -> None:
    models.behave(find("specs/later.md", "task-list"))
    window = open_window("s1")
    window.ask()
    window.write("specs/later.md")
    window.finish()
    assert "specs/later.md reads like a list of open work" in window.ask()


# Files outside the project


@pytest.fixture
def home(swept: Repo) -> Path:
    """
    A made-up home folder beside the project, with a folder for temporary files in it.
    """
    folder = swept.path.parent / "home"
    (folder / "temporary").mkdir(parents=True)
    swept.set_home(folder)
    swept.env.update(dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(folder / "temporary")))
    for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
        swept.env.pop(name, None)
    return folder


def test_a_file_outside_the_project_is_mentioned_once(home: Path, open_window: Open, models: StandIn) -> None:
    window = open_window("s1")
    window.ask()
    window.write(home / "notes/shelves.md", "Buy a shelf.\n")
    window.write(home / "notes/shelves.md", "Buy two shelves.\n")
    window.finish()
    told = window.ask()
    assert told.count("~/notes/shelves.md") == 1
    assert "outside the project" in told
    assert str(home) not in told  # it has the person's name in it
    assert "Buy" not in told
    assert window.ask() == ""
    assert models.calls() == []


def test_a_path_from_where_the_agent_is_counts_too(home: Path, open_window: Open) -> None:
    window = open_window("s1")
    window.ask()
    window.write("../home/notes/shelves.md")
    assert "~/notes/shelves.md" in window.ask()


def test_each_session_hears_about_its_own_files_outside(home: Path, open_window: Open) -> None:
    mine, yours = open_window("s1"), open_window("s2")
    mine.ask()
    yours.ask()
    mine.write(home / "mine.md")
    assert yours.ask() == ""
    assert "~/mine.md" in mine.ask()


@NEEDS_CLOSED_FILES
@IN_CLAUDE_CODE
def test_a_file_outside_is_never_opened(home: Path, open_window: Open) -> None:
    window = open_window("s1")
    window.ask()
    file = home / "shelves.md"
    file.write_text("Buy a shelf.\n", encoding="utf-8")
    file.chmod(0)
    window.tell("PostToolUse", tool_name="Write", tool_input={"file_path": str(file)}, tool_response={})
    window.finish()
    assert "~/shelves.md" in window.ask()


@IN_CLAUDE_CODE
@pytest.mark.parametrize(
    "path",
    [
        "temporary/plan.md",
        ".claude/projects/-kiln/memory/MEMORY.md",
        ".claude/plans/shelves.md",
        ".codex/memories/kiln.md",
        "paint/plan.md",
        "gone.md",
    ],
)
def test_places_that_are_there_for_an_agent_are_not_mentioned(home: Path, open_window: Open, path: str) -> None:
    window = open_window("s1")
    window.repo.git("worktree", "add", "-q", "-b", "paint", str(home / "paint"))
    window.ask()
    window.write(home / path)
    (home / "gone.md").unlink(missing_ok=True)
    assert window.ask() == ""


@IN_CLAUDE_CODE
def test_the_main_folder_is_not_outside_a_worktree(home: Path, swept: Repo, open_window: Open) -> None:
    window = open_window("s1", add_worktree(swept, str(home / "paint")))
    window.ask()
    window.write("docs/plan.md")
    assert window.ask() == ""


@NEEDS_CLOSED_FILES
@IN_CLAUDE_CODE
def test_a_file_outside_stays_closed_when_a_file_inside_is_called_fine(home: Path, open_window: Open) -> None:
    window = open_window("s1")
    window.ask()
    window.write(home / "shelves.md")
    window.write("once.py")
    window.finish()
    assert "~/shelves.md" in window.ask()
    (home / "shelves.md").chmod(0)
    assert "Fine in repo from now on: once.py" in window.ask("fine file once.py")
    assert window.ask() == ""


@IN_CLAUDE_CODE
def test_an_agent_that_changes_what_belongs_to_the_person_is_mentioned(home: Path, open_window: Open) -> None:
    window = open_window("s1")
    window.ask()
    window.write(home / ".claude/CLAUDE.md")
    assert "~/.claude/CLAUDE.md" in window.ask()


@IN_CLAUDE_CODE
def test_a_private_name_in_a_path_is_not_repeated(home: Path, swept: Repo, names: Path, open_window: Open) -> None:
    swept.configure(mode="warn", rules={"names": True}, sweep={"after_reply": True})
    window = open_window("s1")
    window.ask()
    window.write(home / "Blue Heron/plan.md")
    told = window.ask()
    assert "~/***/plan.md" in told
    assert "Heron" not in told
