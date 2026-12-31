"""
What a model says about the files an agent just wrote.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import SCRIPT, Repo
from programs import LIMIT, SAYS_IT_WAITS, find_plain_path, wait_for, wait_until
from stand_in import StandIn, find

LEFTOVER = {"file": "fix_dates.py", "kind": "not-needed", "words": "import re", "why": "It ran once and is done."}

# For what the script does the same for both. Where it does differ, tests/test_whose.py tries each.
ONE_AGENT = pytest.mark.parametrize("session", ["claude"], indirect=True)


class Session:
    """
    A person and an agent talking in a repo, as the hooks of Claude Code or Codex tell it.
    """

    def __init__(self, repo: Repo, models: StandIn, tool: str = "claude", name: str = "s1") -> None:
        self.repo = repo
        self.models = models
        self.tool = tool
        self.name = name

    def tell(self, event: str, **more: object) -> dict[str, Any]:
        turn = "prompt_id" if self.tool == "claude" else "turn_id"
        return self.repo.tell(event, **{"session_id": self.name, turn: "t1", **more})

    def ask(self) -> str:
        """
        The person sends a message. What the agent gets with it.
        """
        self.answer = self.tell("UserPromptSubmit", prompt="Go on")
        if not self.answer:
            return ""
        assert self.answer["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
        return self.answer["hookSpecificOutput"]["additionalContext"]

    def finish(self, **more: object) -> None:
        """
        The agent has replied, and what runs after that has run.
        """
        assert self.tell("Stop", stop_hook_active=False, **more) == {}

    def write(self, path: str, text: str) -> None:
        """
        The agent writes a file with its own tool.
        """
        file = self.repo.path / path
        before = file.read_text(encoding="utf-8") if file.exists() else None
        self.repo.write(path, text)
        if self.tool == "claude":
            given = {"file_path": str(file), "content": text}
            answer = {"type": "create" if before is None else "update", "filePath": str(file), "originalFile": before}
            self.tell("PostToolUse", tool_name="Write", tool_input=given, tool_response=answer)
        else:
            added = "".join(f"+{line}\n" for line in text.splitlines())
            self.patch(f"*** Add File: {path}\n{added}")

    def edit(self, path: str, old: str, new: str) -> None:
        """
        The agent changes one line of a file with its own tool.
        """
        file = self.repo.path / path
        before = file.read_text(encoding="utf-8")
        self.repo.write(path, before.replace(old, new))
        if self.tool == "claude":
            given = {"file_path": str(file), "old_string": old, "new_string": new}
            answer = {"filePath": str(file), "oldString": old, "newString": new, "originalFile": before}
            self.tell("PostToolUse", tool_name="Edit", tool_input=given, tool_response=answer)
        else:
            line = next(line for line in before.splitlines() if old in line)
            self.patch(f"*** Update File: {path}\n@@\n-{line}\n+{line.replace(old, new)}\n")

    def patch(self, changes: str) -> None:
        command = f"*** Begin Patch\n{changes}*** End Patch"
        self.tell("PostToolUse", tool_name="apply_patch", tool_input={"command": command}, tool_response="Exit code: 0")

    def read(self) -> list[str]:
        """
        What the model was given, each time it was asked.
        """
        return [call["asked"] for call in self.models.calls()]


@pytest.fixture(params=["claude", "codex"])
def session(request: pytest.FixtureRequest, repo: Repo, models: StandIn) -> Session:
    switch_on(repo)
    models.put_first(repo.env)
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel here.\n")
    repo.commit()
    return Session(repo, models, request.param)


def switch_on(repo: Repo, **numbers: int) -> None:
    repo.configure(mode="warn", sweep={"after_reply": True, **numbers})


def test_a_finding_waits_for_the_next_message(session: Session) -> None:
    session.models.behave(("import re", LEFTOVER))
    assert session.ask() == ""
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    told = session.ask()
    assert "fix_dates.py may be a leftover" in told
    assert session.ask() == ""


def test_without_the_setting_nothing_is_read(session: Session) -> None:
    session.repo.configure(mode="warn")
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert session.read() == []
    assert not (session.repo.path / ".home-keeper/work").exists()


# What it reads


def test_a_new_file_is_read_in_full_and_only_once(session: Session) -> None:
    session.ask()
    session.repo.write("kiln/shelves.py", "FIRST = 1\nLAST = 2\n")
    session.finish()
    session.ask()
    session.finish()
    (asked,) = session.read()
    assert '<new-file path="kiln/shelves.py">\nFIRST = 1\nLAST = 2\n' in asked


def test_only_the_added_text_of_a_note_or_a_settings_file_is_read(session: Session) -> None:
    session.repo.write("docs/deploy.md", "An old line.\n")
    session.repo.write("kiln/app.json", '{\n"old_port": 1\n}\n')
    session.repo.commit()
    session.ask()
    session.repo.write("docs/deploy.md", "An old line.\nA new line.\n")
    session.repo.write("kiln/app.json", '{\n"new_port": 2,\n"old_port": 1\n}\n')
    session.finish()
    (asked,) = session.read()
    assert '<text-added-to-a-file path="docs/deploy.md">\nA new line.\n</text' in asked
    assert '<text-added-to-a-file path="kiln/app.json">\n"new_port": 2,\n</text' in asked


def test_an_edit_to_existing_code_is_not_read(session: Session) -> None:
    session.repo.write("kiln/shelves.py", "FIRST = 1\n")
    session.repo.commit()
    session.repo.write("kiln/wheels.py", "FIRST = 1\n")  # not in Git yet, and still there before this reply
    session.ask()
    session.repo.write("kiln/shelves.py", "FIRST = 1\nLAST = 2\n")
    session.repo.write("kiln/wheels.py", "FIRST = 1\nLAST = 2\n")
    session.finish()
    assert session.read() == []


def test_what_was_there_before_the_reply_is_not_read(session: Session) -> None:
    session.repo.write("mine.py", "MINE = 1\n")
    session.repo.write("mine.md", "MINE\n")
    session.ask()
    session.repo.write("kiln/shelves.py", "FIRST = 1\n")
    session.finish()
    (asked,) = session.read()
    assert "MINE" not in asked


@pytest.mark.parametrize("is_in_git", [True, False])
def test_what_the_person_added_before_their_message_is_not_read(session: Session, is_in_git: bool) -> None:
    if is_in_git:
        session.repo.write("mine.md", "Committed.\n")
        session.repo.write("kiln/app.json", "{\n}\n")
        session.repo.commit()
    session.repo.write("mine.md", "Committed.\nMINE\n")
    session.repo.write("kiln/app.json", '{\n"MINE": 1\n}\n')
    session.ask()
    session.repo.write("mine.md", "Committed.\nMINE\nFrom the agent.\n")
    session.repo.write("kiln/app.json", '{\n"agent": 2,\n"MINE": 1\n}\n')
    session.repo.commit()
    session.finish()
    (asked,) = session.read()
    assert '<text-added-to-a-file path="mine.md">\nFrom the agent.\n</text' in asked
    assert '<text-added-to-a-file path="kiln/app.json">\n"agent": 2,\n</text' in asked
    assert "MINE" not in asked


@pytest.mark.parametrize("is_in_git", [True, False])
def test_moving_a_file_does_not_make_its_text_new(session: Session, is_in_git: bool) -> None:
    for path in ("draft.md", "tool.py"):
        session.repo.write(path, "MINE = 1\n\nMINE = 2\n")
    if is_in_git:
        session.repo.commit()
    session.ask()
    (session.repo.path / "docs").mkdir()
    (session.repo.path / "draft.md").rename(session.repo.path / "docs/plan.md")
    (session.repo.path / "tool.py").rename(session.repo.path / "docs/tool.py")
    session.finish()
    assert session.read() == []


@pytest.mark.parametrize("is_in_git", [True, False])
def test_only_what_changed_in_a_moved_file_is_read(session: Session, is_in_git: bool) -> None:
    session.repo.write("draft.md", "MINE\n\nMINE TOO\n")
    if is_in_git:
        session.repo.commit()
    session.ask()
    (session.repo.path / "draft.md").unlink()
    session.repo.write("docs/plan.md", "MINE\n\nMINE TOO\nFrom the agent.\n")
    session.finish()
    (asked,) = session.read()
    assert "From the agent." in asked
    assert "MINE" not in asked


def test_moving_a_part_to_another_file_does_not_make_it_new(session: Session) -> None:
    session.repo.write("mine.md", "MINE\nMINE TOO\n")
    session.ask()
    session.repo.write("mine.md", "MINE\n")
    session.repo.write("README.md", "# Kiln Club\n\nMembers book a wheel here.\nMINE TOO\nFrom the agent.\n")
    session.finish()
    (asked,) = session.read()
    assert "\nFrom the agent.\n</text-added-to-a-file>" in asked
    assert "MINE" not in asked


def test_an_older_file_brought_in_from_elsewhere_is_not_read(session: Session) -> None:
    session.ask()
    session.repo.write("docs/letter.md", "MINE\n")
    os.utime(session.repo.path / "docs/letter.md", (1_000_000_000, 1_000_000_000))
    session.finish()
    assert session.read() == []


def test_a_note_too_long_to_remember_is_left_alone(session: Session) -> None:
    switch_on(session.repo, words=20)
    session.repo.commit()
    session.repo.write("mine.md", "MINE\n" * 200)
    session.ask()
    session.repo.write("mine.md", "MINE\n" * 200 + "From the agent.\n")
    session.finish()
    assert session.read() == []
    assert session.ask() == ""


def test_a_file_committed_in_the_same_reply_is_read(session: Session) -> None:
    session.ask()
    session.repo.write("kiln/shelves.py", "FIRST = 1\n")
    session.repo.commit()
    session.finish()
    assert len(session.read()) == 1


def test_older_commits_that_came_in_are_not_read(session: Session) -> None:
    session.repo.git("checkout", "-q", "-b", "other")
    session.repo.write("theirs.py", "THEIRS = 1\n")
    session.repo.env["GIT_COMMITTER_DATE"] = "2020-01-01T00:00:00Z"
    session.repo.commit()
    del session.repo.env["GIT_COMMITTER_DATE"]
    session.repo.git("checkout", "-q", "main")
    session.ask()
    session.repo.git("merge", "-q", "--ff-only", "other")
    session.finish()
    assert session.read() == []


def test_a_file_git_ignores_is_read_only_when_the_agent_wrote_it_directly(session: Session) -> None:
    session.repo.write(".gitignore", "build/\n")
    session.repo.commit()
    session.models.behave(find("build/report.md", "not-needed"), find("build/report.md", "private"))
    session.ask()
    session.repo.write("build/output.txt", "made by a command\n")
    session.write("build/report.md", "All steps are done.")
    session.finish()
    (asked,) = session.read()
    assert "All steps are done." in asked
    assert "made by a command" not in asked
    told = session.ask()
    assert "build/report.md may be a leftover" in told
    assert "private, such as" not in told  # a password belongs in a file that Git ignores


def test_only_what_the_agent_changed_in_a_file_git_ignores_is_read(session: Session) -> None:
    session.repo.write(".gitignore", "local/\n.env\n")
    session.repo.commit()
    session.repo.write("local/plan.md", "MINE\nThe port is 1.\nMINE TOO\n")
    session.repo.write(".env", "MINE=1\nPORT=1\n")
    session.repo.write("local/tool.py", "MINE = 1\n")
    session.ask()
    session.edit("local/plan.md", "is 1", "is 2")
    session.edit(".env", "PORT=1", "PORT=2")
    session.edit("local/tool.py", "1", "2")
    session.finish()
    (asked,) = session.read()
    assert '<text-added-to-a-file path="local/plan.md">\nThe port is 2.\n</text' in asked
    assert '<text-added-to-a-file path=".env">\nPORT=2\n</text' in asked
    assert "MINE" not in asked
    session.ask()
    session.finish()
    assert len(session.read()) == 1


@pytest.mark.parametrize(("new", "read"), [("The port is 2.\n", 1), ("", 0)])
def test_an_edit_is_read_when_the_tool_does_not_tell_what_was_there(session: Session, new: str, read: int) -> None:
    session.repo.write(".gitignore", "local/\n")
    session.repo.commit()
    old = "The port is 1.\n"
    session.repo.write("local/plan.md", f"MINE\n{old}MINE TOO\n")
    session.ask()
    session.repo.write("local/plan.md", f"MINE\n{new}MINE TOO\n")
    given = {"file_path": str(session.repo.path / "local/plan.md"), "old_string": old, "new_string": new}
    session.tell("PostToolUse", tool_name="Edit", tool_input=given, tool_response="Done")
    session.finish()
    asked = session.read()
    assert len(asked) == read
    assert "MINE" not in "".join(asked)


def test_a_file_git_ignores_that_the_agent_made_and_then_edited_is_read_in_full(session: Session) -> None:
    session.repo.write(".gitignore", "local/\n")
    session.repo.commit()
    session.ask()
    session.write("local/plan.md", "First line.\nThe port is 1.\n")
    session.edit("local/plan.md", "is 1", "is 2")
    session.finish()
    (asked,) = session.read()
    assert '<new-file path="local/plan.md">\nFirst line.\nThe port is 2.\n' in asked


def test_ignored_paths_lock_files_and_pictures_are_not_read(session: Session) -> None:
    session.ask()
    session.repo.write("vendor/tool.py", "import re\n")
    session.repo.write("uv.lock", "import re\n")
    session.repo.write("web/package-lock.json", "{}\n")
    session.repo.write("kiln.png", "\0\1\2")
    session.repo.write("photo.png", "\0\1\2" * 1_000_000)
    session.repo.write("folder.pdf", "%PDF-1.7\n" + "x y " * 500_000)
    session.finish()
    assert session.read() == []
    assert session.ask() == ""


def test_a_reply_that_was_broken_off_is_read_after_the_next_one(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.ask()  # there was no end of the reply, or the message came while the agent was at work
    session.finish()
    assert len(session.read()) == 1


def test_an_agent_that_goes_on_in_the_background_is_read_later(session: Session) -> None:
    session.ask()
    session.finish(background_tasks=[{"id": "1", "type": "agent"}])
    session.repo.write("fix_dates.py", "import re\n")
    session.ask()
    session.finish()
    assert len(session.read()) == 1


def test_it_works_before_the_first_commit(bare_repo: Repo, models: StandIn) -> None:
    switch_on(bare_repo)
    models.put_first(bare_repo.env)
    session = Session(bare_repo, models)
    session.ask()
    bare_repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert len(session.read()) == 1


@ONE_AGENT
def test_over_the_limit_it_says_what_it_did_not_read(session: Session) -> None:
    switch_on(session.repo, words=20)
    session.repo.commit()
    session.ask()
    session.repo.write("docs/short.md", "A few words.\n")
    session.repo.write("docs/long.md", "word " * 21)
    session.repo.write("data.csv", "x" * 5000)
    for number in range(8):
        session.repo.write(f"more{number}.csv", "x" * 6000)
    session.finish()
    (asked,) = session.read()
    assert "A few words." in asked
    assert "word word" not in asked
    told = session.ask()
    assert "More than 20 words are new, so this wasn't read: docs/long.md, data.csv" in told
    for number in range(8):
        assert f"more{number}.csv" in told
    assert "docs/long.md" in session.answer["systemMessage"]


# What it asks and says


def test_the_model_is_asked_every_question(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    call = session.models.calls()[0]
    asked = " ".join([*call["args"], call["asked"]])
    for kind in ("private", "other-project", "copy", "not-needed", "wrong-place", "task-list"):
        assert f"- {kind}: " in asked
    assert "Members book a wheel here." in asked


def test_the_model_belongs_to_the_agent_that_is_talking(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    call = session.models.calls()[0]
    assert call["tool"] == session.tool
    assert {"claude": "sonnet", "codex": "gpt-6.2-sol"}[session.tool] in call["args"]


def test_when_all_is_well_nothing_is_said(session: Session) -> None:
    session.ask()
    session.repo.write("kiln/shelves.py", "FIRST = 1\n")
    session.finish()
    assert session.ask() == ""


# Each thing that the agent is asked to do with a finding, and the words that show it is still asked. The rest of the
# sentence can change.
ASKED_OF_THE_AGENT = {
    "know that the person sees nothing of it": "person can't see",
    "give each point a line in the reply": "one line for each",
    "do that after any question": "short answer",
    "doubt the model": "can be wrong",
    "look at the file first": "look at the file",
    "say so when it doesn't agree": "don't agree",
    "say so when the person wanted it that way": "that way",
    "put its own file right": "a file you made",
    "leave its own file when the person wanted it there": "unless",
    "say what it did": "what you did",
    "check that it worked": "really worked",
    "leave any other file to the person": "person to decide",
    "wait for the answer": "before their answer",
    "tell how a file can stay": "fine file",
    "delete with a copy": "remove FILE",
    "keep a copy before a cut": "copy FILE",
}


@ONE_AGENT
def test_the_agent_hears_what_to_do_with_a_finding(session: Session) -> None:
    session.models.behave(("import re", LEFTOVER))
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    _, after = session.ask().split("- fix_dates.py may be a leftover")
    assert [what for what, mark in ASKED_OF_THE_AGENT.items() if mark not in after] == []


@ONE_AGENT
@pytest.mark.parametrize(
    ("kind", "where"),
    [
        ("private", "kiln/mail.py, line 2, may hold something private"),
        ("other-project", "kiln/mail.py, line 2, may tell about another project"),
        ("copy", "kiln/mail.py, line 2, may say again"),
        ("task-list", "kiln/mail.py reads like"),
        ("not-needed", "kiln/mail.py may be a leftover"),
        ("wrong-place", "kiln/mail.py may be in the wrong folder"),
    ],
)
def test_no_word_of_a_file_or_of_the_model_is_repeated(session: Session, kind: str, where: str) -> None:
    session.models.behave(find("kiln/mail.py", kind, "copper-Lantern-3391", "The password copper-Lantern-3391."))
    session.ask()
    session.repo.write("kiln/mail.py", "PORT = 587\nKEY = 'copper-Lantern-3391'\n")
    session.finish()
    work = session.repo.path / ".home-keeper/work"
    kept = "".join(file.read_text(encoding="utf-8") for file in work.rglob("*") if file.is_file())
    told = session.ask()
    assert where in told
    assert "Lantern" not in kept + told
    assert "password copper" not in kept + told


@ONE_AGENT
def test_a_copy_is_told_with_the_file_that_it_looks_like(session: Session) -> None:
    session.repo.write("docs/README.md", "Fire on Tuesdays, not on Mondays.\n")
    session.repo.commit()
    why = "It repeats docs/README.md, which says Lantern."
    session.models.behave(find("docs/plan.md", "copy", "Fire on Tuesdays", why))
    session.ask()
    session.repo.write("docs/plan.md", "# Plan\n\nFire on Tuesdays, says Lantern.\n")
    session.finish()
    told = session.ask()
    assert "docs/plan.md, line 3, may say again what docs/README.md says." in told
    assert "Lantern" not in told


@ONE_AGENT
@pytest.mark.parametrize(
    ("why", "elsewhere"),
    [
        ("docs/plan.md has the same words as the rest.", "is written elsewhere"),
        ("Same as in the README.mdx.", "is written elsewhere"),
        ("It repeats ./README.md.", "README.md says"),
        ("docs/plan.md repeats `README.md`", "README.md says"),
    ],
)
def test_another_file_is_only_named_when_its_whole_path_is_there(session: Session, why: str, elsewhere: str) -> None:
    session.repo.write("README.md", "Fire on Tuesdays, not on Mondays.\n")
    session.repo.write("plan.md", "Fire on Tuesdays, not on Mondays.\n")
    session.repo.commit()
    session.models.behave(find("docs/plan.md", "copy", "Fire on Tuesdays", why))
    session.ask()
    session.repo.write("docs/plan.md", "# Plan\n\nFire on Tuesdays.\n")
    session.finish()
    assert f"docs/plan.md, line 3, may say again what {elsewhere}." in session.ask()


def test_words_that_an_older_version_kept_are_not_repeated(session: Session) -> None:
    session.repo.write("docs/plan.md", "Ask Lantern.\n")
    session.ask()
    kept = [[["docs/plan.md", "copy", "", ' ("Ask Lantern"): It repeats Lantern.']], []]
    (session.repo.path / ".home-keeper/work/waiting/1.json").write_text(json.dumps(kept), encoding="utf-8")
    told = session.ask()
    assert "docs/plan.md may say again" in told
    assert "Lantern" not in told


@ONE_AGENT
def test_open_work_in_an_agreed_file_is_no_stray_task_list(session: Session) -> None:
    session.repo.configure(
        mode="warn",
        root_allow=["README.md", "TASKS.md", "CONTRIBUTING.md"],
        working_files=["docs/status.md"],
        limits={"docs/ideas.md": 400, "README.md": 900, "docs/plan*.md": 300},
        sweep={"after_reply": True},
        setup={"kept_lists": ["docs/backlog.md"]},  # what the person wants beside the tickets
    )
    agreed = ["docs/status.md", "docs/ideas.md", "docs/backlog.md"]
    stray = ["TASKS.md", "CONTRIBUTING.md", "docs/plan-b.md", "README.md"]
    session.models.behave(
        *(find(file, "task-list") for file in agreed + stray),
        find("docs/ideas.md", "private"),
        find("docs/status.md", "other-project"),
    )
    session.ask()
    for file in agreed + stray:
        session.repo.write(file, f"- [ ] x {file}\n")
    session.finish()
    told = session.ask()
    for file in agreed:
        assert f"{file} reads like" not in told
    for file in stray:
        assert f"{file} reads like a list of open work" in told
    assert "docs/ideas.md, line 1, may hold something private" in told
    assert "docs/status.md, line 1, may tell about another project" in told


@ONE_AGENT
def test_what_the_rules_said_is_not_said_again(session: Session) -> None:
    session.models.behave(find("PLAN.md", "wrong-place"), find("plan.py", "wrong-place"))
    session.ask()
    session.repo.write("PLAN.md", "A plan.\n")
    session.repo.write("plan.py", "PLAN = 1\n")
    session.finish()
    told = session.ask()
    assert "PLAN.md" not in told
    assert "plan.py may be in the wrong folder" in told


@ONE_AGENT
def test_the_same_point_is_made_once_in_a_session_unless_it_is_private(session: Session) -> None:
    session.models.behave(find("docs/plan.md", "not-needed"), find("docs/plan.md", "private"))
    session.ask()
    session.repo.write("docs/plan.md", "x one\n")
    session.finish()
    assert "leftover" in session.ask()
    session.repo.write("docs/plan.md", "x two two\n")
    session.finish()
    told = session.ask()
    assert "leftover" not in told
    assert "docs/plan.md, line 1, may hold something private" in told


@ONE_AGENT
@pytest.mark.parametrize("kind", ["not-needed", "private"])
def test_what_two_sessions_found_in_the_same_file_is_said_once(session: Session, kind: str) -> None:
    other = Session(session.repo, session.models, session.tool, "s2")
    session.models.behave(find("a.py", kind))
    session.ask()
    other.ask()
    session.repo.write("a.py", "x\n")
    session.finish()
    other.finish()
    assert len(session.read()) == 1  # the second one knows that it was read
    assert session.ask().count("a.py") == 1
    assert other.ask() == ""


@ONE_AGENT
def test_a_file_that_goes_while_the_model_reads_takes_no_other_finding_along(session: Session) -> None:
    gone = str(session.repo.path / "gone.md")
    session.models.behave(
        find("gone.md", "private"), find("a.py", "not-needed"), hook={"command": ["rm", gone], "stdin": ""}
    )
    session.ask()
    session.repo.write("gone.md", "x\n")
    session.repo.write("a.py", "x\n")
    session.finish()
    told = session.ask()
    assert "a.py" in told
    assert "gone.md" not in told


@ONE_AGENT
@pytest.mark.parametrize("kept", ["s1.json", "s1.wrote"])
@pytest.mark.parametrize("damage", ["{", "[]\n", "[[], 1, 2]\n", '"x"\n'])
def test_what_is_kept_of_a_session_may_be_damaged(session: Session, kept: str, damage: str) -> None:
    session.models.behave(find("a.py", "not-needed"), find("b.py", "not-needed"))
    session.ask()
    session.repo.write(f".home-keeper/work/sessions/{kept}", damage)
    session.repo.write("a.py", "x\n")
    session.finish()
    session.ask()
    session.repo.write("b.py", "x\n")
    session.finish()
    assert "b.py" in session.ask()


@ONE_AGENT
def test_a_finding_waits_on_when_git_fails(session: Session) -> None:
    session.models.behave(find("a.py", "not-needed"))
    session.ask()
    session.repo.write("a.py", "x\n")
    session.finish()
    index = session.repo.path / ".git/index"
    good = index.read_bytes()
    index.write_bytes(b"damaged")
    assert "The sweep can't run" in session.ask()
    index.write_bytes(good)
    assert "a.py" in session.ask()
    assert session.ask() == ""


def test_two_messages_at_once_get_a_finding_once(session: Session) -> None:
    session.models.behave(find("a.py", "not-needed"))
    session.ask()
    session.repo.write("a.py", "x\n")
    session.finish()
    waiting = session.repo.path / ".home-keeper/work/waiting"
    (found,) = waiting.iterdir()
    for number in range(500):  # enough to be still reading when the next message comes
        shutil.copy(found, waiting / f"{number}.json")
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(session.repo.path), "prompt_id": "t1"}
    messages = [start_hook(session.repo, {**event, "session_id": f"m{number}"}) for number in range(6)]
    for message in messages:  # each one waits for the end of its text, and then they all go on at once
        end_event(message)
    answers = [message.communicate() for message in messages]
    assert [message.returncode for message in messages] == [0] * 6, answers
    assert "".join(said for said, _ in answers).count("a.py") == 1


@ONE_AGENT
@pytest.mark.parametrize(
    "damage",
    [
        b"[[",
        b"[]",
        b"\xff",
        b'[[["a.py"]], []]',
        b"[[], 3]",
        b'{"points": []}',
        b'[[["a", "b", "c", "d"]], []]',
        b'[[["a", ["b"], 1, ""]], []]',
    ],
)
def test_a_damaged_finding_is_one_line_once(session: Session, damage: bytes) -> None:
    session.models.behave(find("a.py", "not-needed"))
    session.ask()
    session.repo.write("a.py", "x\n")
    session.finish()
    for name in ("1.json", "2.json"):
        (session.repo.path / ".home-keeper/work/waiting" / name).write_bytes(damage)
    told = session.ask()
    assert "a.py" in told
    assert told.count("couldn't be read") == 1
    assert session.ask() == ""


@ONE_AGENT
def test_a_finding_about_a_file_that_is_gone_or_was_not_new_is_dropped(session: Session) -> None:
    session.models.behave(find("a.py", "not-needed"), ("path=", {**LEFTOVER, "file": "README.md"}))
    session.ask()
    session.repo.write("a.py", "x = 1\n")
    session.finish()
    (session.repo.path / "a.py").unlink()
    assert session.ask() == ""


@ONE_AGENT
def test_many_findings_come_in_parts(session: Session) -> None:
    files = [f"kiln/part{number:02}.py" for number in range(12)]
    session.models.behave(*(find(file, "not-needed") for file in files))
    session.ask()
    for file in files:
        session.repo.write(file, "x = 1\n")
    session.finish()
    assert session.ask().count("\n- ") == 10
    assert session.ask().count("\n- ") == 2


# Work goes on


@pytest.mark.parametrize(
    ("behaviour", "seconds", "words"),
    [
        ({"does": "fail"}, LIMIT, "model"),
        ({"does": "sleep"}, 1, "took longer than 1 second"),
        ({"says": "All is well."}, LIMIT, "can't be read"),
        ({"says": "{}"}, LIMIT, "can't be read"),
        ({"says": '{"findings": [3]}'}, LIMIT, "can't be read"),
        (
            {"says": '{"findings": [{"file": "fix_dates.py", "kind": "ugly", "words": "", "why": ""}]}'},
            LIMIT,
            "can't be read",
        ),
    ],
)
def test_a_model_without_a_useful_answer_is_one_line(
    session: Session, behaviour: dict[str, Any], seconds: int, words: str
) -> None:
    switch_on(session.repo, seconds=seconds)
    session.repo.commit()
    session.models.behave(**behaviour)
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    told = session.ask()
    assert "No model read what is new in fix_dates.py: " in told
    assert words in told
    assert "1 seconds" not in told
    assert "\n" not in told
    assert session.answer["systemMessage"].startswith("home-keeper: No model read")
    assert session.ask() == ""
    (run,) = session.repo.read_runs()
    assert words in run["failed"]
    assert bool(run["tokens"]) == ("says" in behaviour)


def test_a_model_that_is_not_installed_is_one_line(session: Session) -> None:
    session.repo.env["PATH"] = find_plain_path()
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert f"{session.tool} isn't installed here" in session.ask()


def test_wrong_settings_never_hold_up_a_message(session: Session) -> None:
    session.repo.configure(sweep={"after_replies": True})
    session.finish()
    assert "unknown setting sweep.after_replies" in session.ask()


@pytest.mark.parametrize(
    ("wrong", "said"),
    [({"after_reply": 1}, "sweep.after_reply must be true or false"), ({"words": True}, "must be a whole number")],
)
def test_a_wrong_value_is_named(repo: Repo, wrong: dict[str, object], said: str) -> None:
    repo.configure(sweep=wrong)
    assert said in repo.keeper("check").stderr


def test_the_first_reply_after_a_clean_up_is_not_read(session: Session) -> None:
    session.ask()
    session.repo.git("clean", "-q", "-xfd")
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert session.read() == []
    assert session.ask() == ""


# One at a time, and never another


def start_hook(repo: Repo, event: dict[str, str], *flags: str, sign: Path | None = None) -> subprocess.Popen[str]:
    """
    With a sign, it makes that file when it is about to wait for its turn.
    """
    says_so = ["-c", SAYS_IT_WAITS, str(sign)] if sign else []
    process = subprocess.Popen(
        [sys.executable, *says_so, str(SCRIPT), "hook", *flags],
        cwd=repo.path,
        env=repo.env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )
    assert process.stdin
    process.stdin.write(json.dumps(event))
    process.stdin.flush()
    return process


def end_event(hook: subprocess.Popen[str]) -> None:
    """
    A hook starts its work once it has the whole event.
    """
    assert hook.stdin
    hook.stdin.close()
    hook.stdin = None


def start_sweep(session: Session, sign: Path | None = None) -> subprocess.Popen[str]:
    event = {"hook_event_name": "Stop", "session_id": session.name, "cwd": str(session.repo.path)}
    process = start_hook(session.repo, event, sign=sign)
    end_event(process)
    return process


def wait_for_calls(models: StandIn, number: int) -> None:
    wait_until(lambda: len(models.calls()) >= number, "the model was never asked")


def test_a_hook_inside_the_model_does_nothing(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    message = {"hook_event_name": "UserPromptSubmit", "session_id": "s2", "cwd": str(session.repo.path)}
    session.models.behave(hook={"command": [sys.executable, str(SCRIPT), "hook"], "stdin": json.dumps(message)})
    session.finish()
    assert len(session.read()) == 1
    session.repo.write("more.py", "import re\n")
    Session(session.repo, session.models, session.tool, "s2").finish()
    assert len(session.read()) == 1  # nobody sent a message in that session, so nothing is new in it


def test_a_second_sweep_waits_for_the_first(session: Session, tmp_path: Path) -> None:
    other = Session(session.repo, session.models, name="s2")
    session.ask()
    other.ask()
    answer, waits = tmp_path / "answer", tmp_path / "waits"
    session.models.behave(until=answer)
    session.repo.write("fix_dates.py", "import re\n")
    first = start_sweep(session)
    wait_for_calls(session.models, 1)
    session.repo.write("more.py", "import re\n")
    second = start_sweep(other, sign=waits)
    wait_for(waits)
    assert len(session.read()) == 1
    answer.touch()
    assert (first.wait(LIMIT), second.wait(LIMIT)) == (0, 0)
    _, asked = session.read()
    assert '<new-file path="more.py">' in asked
    assert '<new-file path="fix_dates.py">' not in asked  # the first one was done with it by then
    assert other.ask() == ""  # and nobody stopped it


def test_a_sweep_that_was_killed_is_said(session: Session) -> None:
    session.models.behave(does="sleep")
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    running = start_sweep(session)
    wait_for_calls(session.models, 1)
    assert session.ask() == ""  # it is still at work
    running.kill()
    running.wait()
    assert "stopped before it finished, so this wasn't read: fix_dates.py." in session.ask()
    assert session.ask() == ""


# What it keeps


def test_each_run_leaves_one_line_with_its_tokens(session: Session) -> None:
    session.models.behave(("import re", LEFTOVER))
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    (run,) = session.repo.read_runs()
    assert (run["step"], run["tool"], run["files"], run["findings"]) == ("sweep", session.tool, 1, 1)
    used = {"claude": {"new": 1153, "cached": 30, "out": 8}, "codex": {"new": 1226, "cached": 13440, "out": 9}}
    assert run["tokens"] == used[session.tool]


@ONE_AGENT
def test_git_ignores_the_working_folder(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert ".home-keeper/work" not in session.repo.run("git", "status", "--porcelain", "-uall").stdout


def test_switching_the_sweep_off_is_told_to_the_person(session: Session) -> None:
    rules = {"on_save": False, "on_commit": False}
    session.repo.configure(mode="warn", rules=rules, sweep={"after_reply": True})
    session.repo.commit()
    session.repo.configure(mode="warn", rules=rules)
    assert "sweep.after_reply is off" in session.repo.check_staged().stdout


def test_a_new_project_has_the_sweep_off(bare_repo: Repo) -> None:
    bare_repo.keeper("install", str(bare_repo.path))
    settings = json.loads((bare_repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    assert settings["sweep"]["after_reply"] is False
