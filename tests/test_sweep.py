"""
What a model says about the files an agent just wrote.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from typing import Any

import pytest
from conftest import SCRIPT, Repo
from stand_in import StandIn

LEFTOVER = {"file": "fix_dates.py", "kind": "not-needed", "words": "import re", "why": "It ran once and is done."}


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
        told = {"hook_event_name": event, "session_id": self.name, "cwd": str(self.repo.path), turn: "t1", **more}
        done = self.repo.keeper("hook", stdin=json.dumps(told))
        assert (done.returncode, done.stderr) == (0, "")
        return json.loads(done.stdout) if done.stdout else {}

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
        self.repo.write(path, text)
        if self.tool == "claude":
            given = {"file_path": str(self.repo.path / path), "content": text}
            self.tell("PostToolUse", tool_name="Write", tool_input=given)
        else:
            patch = f"*** Begin Patch\n*** Add File: {path}\n+{text}\n*** End Patch"
            self.tell("PostToolUse", tool_name="apply_patch", tool_input={"command": patch})

    def read(self) -> list[str]:
        """
        What the model was given, each time it was asked.
        """
        return [call["asked"] for call in self.models.calls()]


@pytest.fixture(params=["claude", "codex"])
def session(request: pytest.FixtureRequest, repo: Repo, models: StandIn) -> Session:
    switch_on(repo)
    repo.env["PATH"] = f"{models.folder}{os.pathsep}{repo.env['PATH']}"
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
    assert "fix_dates.py" in told
    assert "It ran once and is done." in told
    assert session.ask() == ""


def test_without_the_setting_nothing_is_read(session: Session) -> None:
    session.repo.configure(mode="warn")
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert session.read() == []
    assert not (session.repo.path / ".home-keeper/work").exists()


def find(file: str, kind: str, words: str = "x", why: str = "Because.") -> tuple[str, dict[str, str]]:
    """
    The model reports this each time it reads the file.
    """
    return f'path="{file}"', {"file": file, "kind": kind, "words": words, "why": why}


def read_runs(repo: Repo) -> list[dict[str, Any]]:
    lines = (repo.path / ".home-keeper/work/runs.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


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


def test_ignored_paths_lock_files_and_pictures_are_not_read(session: Session) -> None:
    session.ask()
    session.repo.write("vendor/tool.py", "import re\n")
    session.repo.write("uv.lock", "import re\n")
    session.repo.write("web/package-lock.json", "{}\n")
    session.repo.write("kiln.png", "\0\1\2")
    session.finish()
    assert session.read() == []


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
    bare_repo.env["PATH"] = f"{models.folder}{os.pathsep}{bare_repo.env['PATH']}"
    session = Session(bare_repo, models)
    session.ask()
    bare_repo.write("fix_dates.py", "import re\n")
    session.finish()
    assert len(session.read()) == 1


def test_over_the_limit_it_says_what_it_did_not_read(session: Session) -> None:
    switch_on(session.repo, words=20)
    session.repo.commit()
    session.ask()
    session.repo.write("docs/short.md", "A few words.\n")
    session.repo.write("docs/long.md", "word " * 21)
    session.repo.write("data.csv", "x" * 5000)
    session.finish()
    (asked,) = session.read()
    assert "A few words." in asked
    assert "word word" not in asked
    told = session.ask()
    assert "More than 20 words are new, so this wasn't read: docs/long.md, data.csv." in told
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


def test_the_agent_hears_what_it_may_do_itself(session: Session) -> None:
    session.models.behave(("import re", LEFTOVER))
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    told = session.ask()
    assert "can be wrong" in told
    assert "a file you made in this conversation is yours to put right" in told
    assert "after a look that it really worked" in told
    assert "any other file, is for the person to decide" in told


@pytest.mark.parametrize("kind", ["private", "other-project"])
def test_private_words_are_never_repeated(session: Session, kind: str) -> None:
    session.models.behave(find("kiln/mail.py", kind, "copper-Lantern-3391", "The password copper-Lantern-3391."))
    session.ask()
    session.repo.write("kiln/mail.py", "PORT = 587\nKEY = 'copper-Lantern-3391'\n")
    session.finish()
    work = session.repo.path / ".home-keeper/work"
    kept = "".join(file.read_text(encoding="utf-8") for file in work.rglob("*") if file.is_file())
    told = session.ask()
    assert "kiln/mail.py, line 2, may" in told
    assert "Lantern" not in kept + told


def test_open_work_in_an_agreed_file_is_no_stray_task_list(session: Session) -> None:
    allowed = ["README.md", "TASKS.md"]
    session.repo.configure(
        mode="warn", root_allow=allowed, working_files=["docs/status.md"], sweep={"after_reply": True}
    )
    session.models.behave(
        find("TASKS.md", "task-list"),
        find("docs/status.md", "task-list"),
        find("docs/ideas.md", "task-list"),
        find("README.md", "task-list"),
        find("TASKS.md", "private"),
        find("docs/status.md", "other-project"),
    )
    session.ask()
    session.repo.write("TASKS.md", "- [ ] x\n")
    session.repo.write("docs/status.md", "- [ ] x\n")
    session.repo.write("docs/ideas.md", "- [ ] x\n")
    session.repo.write("README.md", "- [ ] x\n")
    session.finish()
    told = session.ask()
    assert "TASKS.md reads like" not in told
    assert "docs/status.md reads like" not in told
    assert "docs/ideas.md reads like a list of open work" in told
    assert "README.md reads like a list of open work" in told
    assert "TASKS.md, line 1, may hold something private" in told
    assert "docs/status.md, line 1, may tell about another project" in told


def test_what_the_rules_said_is_not_said_again(session: Session) -> None:
    session.models.behave(find("PLAN.md", "wrong-place"), find("plan.py", "wrong-place"))
    session.ask()
    session.repo.write("PLAN.md", "A plan.\n")
    session.repo.write("plan.py", "PLAN = 1\n")
    session.finish()
    told = session.ask()
    assert "PLAN.md" not in told
    assert "plan.py may be in the wrong folder" in told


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


def test_a_finding_about_a_file_that_is_gone_or_was_not_new_is_dropped(session: Session) -> None:
    session.models.behave(find("a.py", "not-needed"), ("path=", {**LEFTOVER, "file": "README.md"}))
    session.ask()
    session.repo.write("a.py", "x = 1\n")
    session.finish()
    (session.repo.path / "a.py").unlink()
    assert session.ask() == ""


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
    ("behaviour", "words"),
    [
        ({"does": "fail"}, "model"),
        ({"does": "sleep"}, "took longer than 1 seconds"),
        ({"says": "All is well."}, "can't be read"),
    ],
)
def test_a_model_without_a_useful_answer_is_one_line(session: Session, behaviour: dict[str, str], words: str) -> None:
    switch_on(session.repo, seconds=1)
    session.repo.commit()
    session.models.behave(**behaviour)
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    told = session.ask()
    assert "No model read what is new in fix_dates.py: " in told
    assert words in told
    assert "\n" not in told
    assert session.answer["systemMessage"].startswith("home-keeper: No model read")
    assert session.ask() == ""
    (run,) = read_runs(session.repo)
    assert words in run["failed"]
    assert bool(run["tokens"]) == ("says" in behaviour)


def test_a_model_that_is_not_installed_is_one_line(session: Session) -> None:
    session.repo.env["PATH"] = "/usr/bin:/bin"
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


def start_sweep(session: Session) -> subprocess.Popen[str]:
    told = {"hook_event_name": "Stop", "session_id": session.name, "cwd": str(session.repo.path)}
    process = subprocess.Popen(
        [sys.executable, str(SCRIPT), "hook"],
        cwd=session.repo.path,
        env=session.repo.env,
        stdin=subprocess.PIPE,
        text=True,
    )
    assert process.stdin
    process.stdin.write(json.dumps(told))
    process.stdin.close()
    return process


def wait_for_calls(session: Session, number: int) -> None:
    limit = time.monotonic() + 10
    while len(session.read()) < number:
        assert time.monotonic() < limit, "the model was never asked"
        time.sleep(0.05)


def test_a_hook_inside_the_model_does_nothing(session: Session) -> None:
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    message = {"hook_event_name": "UserPromptSubmit", "session_id": "s2", "cwd": str(session.repo.path)}
    session.models.behave(hook={"command": [sys.executable, str(SCRIPT), "hook"], "stdin": json.dumps(message)})
    session.finish()
    assert len(session.read()) == 1
    assert not (session.repo.path / ".home-keeper/work/sessions/s2.json").exists()


def test_a_second_sweep_waits_for_the_first(session: Session) -> None:
    switch_on(session.repo, seconds=3)
    session.repo.commit()
    other = Session(session.repo, session.models, name="s2")
    session.ask()
    other.ask()
    session.models.behave(does="sleep")
    session.repo.write("fix_dates.py", "import re\n")
    first = start_sweep(session)
    wait_for_calls(session, 1)
    second = start_sweep(other)
    time.sleep(1)
    assert len(session.read()) == 1
    first.wait(20)
    second.wait(20)
    assert len(session.read()) == 2


def test_a_sweep_that_was_killed_is_said(session: Session) -> None:
    session.models.behave(does="sleep")
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    running = start_sweep(session)
    wait_for_calls(session, 1)
    assert session.ask() == ""  # it is still at work
    running.send_signal(signal.SIGKILL)
    running.wait()
    assert "stopped before it finished, so this wasn't read: fix_dates.py." in session.ask()
    assert session.ask() == ""


# What it keeps


def test_each_run_leaves_one_line_with_its_tokens(session: Session) -> None:
    session.models.behave(("import re", LEFTOVER))
    session.ask()
    session.repo.write("fix_dates.py", "import re\n")
    session.finish()
    (run,) = read_runs(session.repo)
    assert (run["step"], run["tool"], run["files"], run["findings"]) == ("sweep", session.tool, 1, 1)
    used = {"claude": {"new": 1153, "cached": 30, "out": 8}, "codex": {"new": 1226, "cached": 13440, "out": 9}}
    assert run["tokens"] == used[session.tool]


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
