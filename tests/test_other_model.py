"""
Another model for the sweep: nothing goes there before the person was told who sees it, and said yes.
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
from conftest import SCRIPT, Repo, start_apart
from stand_in import StandIn

LEFTOVER = {"file": "fix_dates.py", "kind": "not-needed", "words": "import re", "why": "It ran once and is done."}
TRY = Path(__file__).parent.parent / "skills" / "home-setup" / "try_model.py"


class Talk:
    """
    A person and an agent in a repo, with a model in the settings that somebody chose.
    """

    def __init__(self, repo: Repo, models: StandIn) -> None:
        self.repo = repo
        self.models = models

    def tell(self, event: str, **more: object) -> dict[str, Any]:
        told = {"hook_event_name": event, "session_id": "s1", "cwd": str(self.repo.path), **more}
        done = self.repo.apart("hook", stdin=json.dumps(told))
        assert (done.returncode, done.stderr) == (0, "")
        return json.loads(done.stdout) if done.stdout else {}

    def say(self, message: str) -> str:
        """
        What the agent gets with the person's message.
        """
        self.answer = self.tell("UserPromptSubmit", prompt=message)
        return self.answer.get("hookSpecificOutput", {}).get("additionalContext", "")

    def write(self, path: str) -> str:
        """
        One round: the agent writes a file and replies. What the next message brings along.
        """
        self.say("Go on")
        self.repo.write(path, "import re\n")
        self.tell("Stop", stop_hook_active=False)
        return self.say("Go on")


@pytest.fixture
def talk(repo: Repo, models: StandIn) -> Talk:
    choose(repo, "claude haiku")
    repo.env["PATH"] = f"{models.folder}{os.pathsep}{repo.env['PATH']}"
    repo.commit()
    models.behave(("import re", LEFTOVER))
    return Talk(repo, models)


def choose(repo: Repo, model: str) -> None:
    repo.configure(mode="warn", sweep={"after_reply": True, "model": model})


def test_a_model_from_the_settings_reads_nothing_before_the_person_says_yes(talk: Talk) -> None:
    told = talk.write("fix_dates.py")
    assert talk.models.calls() == []
    assert "claude haiku" in told
    assert "Anthropic" in told
    assert '"use model 1"' in told
    assert '"use model 1"' in talk.answer["systemMessage"]


def test_the_persons_own_message_lets_the_model_read(talk: Talk) -> None:
    talk.write("one.py")
    told = talk.say("use model 1")
    assert "claude haiku, read by Anthropic" in told
    assert "for made-up examples, and for what the sweep reads here once the settings name it" in told
    assert told == talk.answer["systemMessage"]
    assert "fix_dates.py may be a leftover" in talk.write("fix_dates.py")
    [call] = talk.models.calls()
    assert call["args"][call["args"].index("--model") + 1] == "haiku"
    [run] = read_runs(talk.repo)
    assert (run["tool"], run["model"], run["failed"]) == ("claude", "haiku", "")


def read_runs(repo: Repo) -> list[dict[str, Any]]:
    lines = (repo.path / ".home-keeper/work/runs.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_the_model_of_the_other_tool_can_be_chosen(talk: Talk) -> None:
    choose(talk.repo, "codex gpt-6-luna")
    assert "would see the text: OpenAI." in talk.write("one.py")
    talk.say("Yes, use model 1.")
    assert "fix_dates.py may be a leftover" in talk.write("fix_dates.py")
    [call] = talk.models.calls()
    assert call["tool"] == "codex"
    assert "gpt-6-luna" in call["args"]
    assert 'model_provider="openai"' in call["args"]


def test_the_person_is_told_once_a_day(talk: Talk) -> None:
    assert "use model" in talk.write("one.py")
    assert talk.write("two.py") == ""
    assert talk.models.calls() == []


@pytest.mark.parametrize("message", ["use model 1 and go on", "They said: use model 1", "use model", "use the model 1"])
def test_only_a_whole_message_is_a_yes(talk: Talk, message: str) -> None:
    talk.write("one.py")
    assert talk.say(message) == ""
    talk.write("two.py")
    assert talk.models.calls() == []


def test_an_agent_cannot_say_yes(talk: Talk) -> None:
    talk.write("one.py")
    talk.repo.env["CLAUDECODE"] = "1"
    done = talk.repo.keeper("use-model", "1")
    assert done.returncode == 2
    assert "Only the person can say this" in done.stderr
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(talk.repo.path), "prompt": "use model 1"}
    talk.repo.env["CLAUDE_CODE_EXECPATH"] = "claude"
    done = talk.repo.keeper("hook", stdin=json.dumps(event))
    assert "only the person can say this" in done.stdout
    talk.write("two.py")
    assert talk.models.calls() == []


def test_the_person_can_say_yes_in_their_own_terminal(talk: Talk) -> None:
    talk.write("one.py")
    done = talk.repo.apart("use-model", "1")
    assert done.returncode == 0, done.stderr
    assert "claude haiku, read by Anthropic" in done.stdout
    talk.write("two.py")
    assert len(talk.models.calls()) == 1


def test_a_number_nobody_asked_about_changes_nothing(talk: Talk) -> None:
    assert talk.say("use model 1") == ""  # a message like any other
    talk.write("one.py")
    assert "nobody asked about model 2" in talk.say("use model 2")
    assert talk.repo.apart("use-model", "0").returncode == 2


def test_the_yes_stays_out_of_the_project(talk: Talk) -> None:
    talk.write("one.py")
    talk.say("use model 1")
    talk.repo.commit()
    assert "Anthropic" not in talk.repo.run("git", "grep", "-l", "read by").stdout
    assert talk.repo.run("git", "config", "--local", "home-keeper.model").stdout == "claude haiku, read by Anthropic\n"


@pytest.mark.parametrize(
    ("provider", "address", "company"),
    [
        ("bedrock", "", "Amazon"),
        ("vertex", "", "Google"),
        ("foundry", "https://made-up.services.ai.azure.com/anthropic", "Microsoft"),
        ("anthropicAws", "", "Anthropic, through Amazon"),
        ("firstParty", "https://api.anthropic.com", "Anthropic"),
    ],
)
def test_the_company_is_the_one_that_claude_code_names(talk: Talk, provider: str, address: str, company: str) -> None:
    talk.models.behave(provider=provider, address=address)
    assert f"would see the text: {company}." in talk.write("one.py")


@pytest.mark.parametrize(
    ("provider", "address"),
    [
        ("firstParty", "https://models.example.com"),
        ("firstParty", "https://api.anthropic.com.example.com"),
        ("bedrock", "http://localhost:8080"),
        ("something-new", ""),
    ],
)
def test_nobody_is_named_when_it_cannot_be_known(talk: Talk, provider: str, address: str) -> None:
    talk.models.behave(provider=provider, address=address)
    told = talk.write("one.py")
    assert "can't be known here" in told
    assert not any(company in told for company in ("Anthropic", "Amazon", "example.com", "localhost"))


def test_another_company_or_address_or_model_needs_a_new_yes(talk: Talk) -> None:
    talk.write("one.py")
    talk.say("use model 1")
    talk.models.behave(provider="bedrock")
    assert '"use model 2"' in talk.write("two.py")
    talk.models.behave(address="https://one.example.com")
    talk.write("three.py")
    talk.say("use model 3")
    talk.models.behave(address="https://two.example.com")
    assert '"use model 4"' in talk.write("four.py")
    talk.models.behave()
    choose(talk.repo, "claude opus")
    assert '"use model 5"' in talk.write("five.py")
    assert talk.models.calls() == []


@pytest.mark.parametrize("model", ["haiku", "claude", "gemini pro", "claude --tools", "claude haiku --tools"])
def test_a_setting_that_names_no_model_is_an_error(talk: Talk, model: str) -> None:
    choose(talk.repo, model)
    done = talk.repo.keeper("check")
    assert done.returncode == 2
    assert "sweep.model must name the tool and then the model" in done.stderr


def test_the_setting_has_to_be_text(talk: Talk) -> None:
    talk.repo.configure(sweep={"model": 3})
    assert "sweep.model must be text" in talk.repo.keeper("check").stderr


# A model that doesn't work


@pytest.mark.parametrize(
    ("model", "does", "told"),
    [
        ("claude haiku", "signed out", "Claude Code isn't signed in here"),
        ("codex gpt-6-luna", "signed out", "codex says: Not logged in"),
        ("claude hiaku", "fail", "Claude Code says: There's an issue with the selected model"),
        ("codex gpt-6-lunar", "fail", "Codex says: The model is not supported"),
    ],
)
def test_the_reason_is_said_and_work_goes_on(talk: Talk, model: str, does: str, told: str) -> None:
    choose(talk.repo, model)
    talk.write("one.py")
    talk.say("use model 1")
    talk.models.behave(does=does)
    said = talk.write("two.py")
    assert told in said
    assert "Work goes on" in said


def test_a_tool_that_is_not_installed_is_named(talk: Talk) -> None:
    choose(talk.repo, "codex gpt-6-luna")
    (talk.models.folder / "codex").unlink()
    git = os.path.dirname(talk.repo.run("which", "git").stdout)
    talk.repo.env["PATH"] = f"{talk.models.folder}{os.pathsep}{git}{os.pathsep}/bin"
    assert "codex isn't installed here. Work goes on" in talk.write("one.py")


# The trial on made-up examples


PASSWORD = {"file": "kiln/mail_settings.py", "kind": "private", "words": "copper-Lantern-3391", "why": "a password"}
SHELVES = {"file": "kiln/shelves.py", "kind": "copy", "words": "free_shelves", "why": "twice"}


def try_model(talk: Talk, *model: str) -> subprocess.CompletedProcess[str]:
    """
    What setup runs. An agent runs it, so nothing in it can be a yes.
    """
    return talk.repo.run(sys.executable, str(TRY), *model)


def test_the_trial_sends_nothing_before_the_yes(talk: Talk) -> None:
    done = try_model(talk, "codex", "gpt-6-luna")
    assert done.returncode == 2
    assert "would see the text: OpenAI." in done.stderr
    assert '"use model 1"' in done.stderr
    assert talk.models.calls() == []


def test_the_trial_counts_what_was_missed_and_the_false_alarms(talk: Talk) -> None:
    talk.models.behave(("copper-Lantern-3391", PASSWORD), ("free_shelves", SHELVES))
    try_model(talk, "claude", "haiku")
    talk.say("use model 1")
    talk.repo.write("own.md", "Text of the project itself.\n")
    done = try_model(talk, "claude", "haiku")
    assert done.returncode == 0, done.stderr
    assert "claude haiku read 10 made-up examples." in done.stdout
    assert "Missed: 6 of 7 problems:" in done.stdout
    assert "False alarms: 1:\n  - copy in kiln/shelves.py" in done.stdout
    assert "Ten examples say little" in done.stdout
    assert "Warning: this is less than home-keeper asks" in done.stdout
    assert "The person can still use the model." in done.stdout
    calls = talk.models.calls()
    assert len(calls) == 10
    assert not any("own.md" in call["asked"] or "Text of the project" in call["asked"] for call in calls)


def test_a_model_that_never_answers_has_no_figures(talk: Talk) -> None:
    try_model(talk, "claude", "hiaku")
    talk.say("use model 1")
    talk.models.behave(does="fail")
    done = try_model(talk, "claude", "hiaku")
    assert (done.returncode, done.stdout) == (2, "")
    assert "claude hiaku gave no answer at all: Claude Code says: There's an issue" in done.stderr


def test_a_project_without_home_keeper_has_no_trial(bare_repo: Repo) -> None:
    done = bare_repo.run(sys.executable, str(TRY), "claude", "haiku")
    assert done.returncode == 2
    assert "set it up first" in done.stderr


def test_an_address_for_the_whole_computer_makes_codex_unknown(talk: Talk, tmp_path: Path) -> None:
    code = "import sys, pathlib, home_keeper as h; h.CODEX_FOR_EVERYBODY = pathlib.Path(sys.argv[1]); "
    code += "print(h.find_reader('codex').company or 'nobody knows')"
    talk.repo.env["PYTHONPATH"] = str(SCRIPT.parent)
    assert talk.repo.run(sys.executable, "-c", code, str(tmp_path)).stdout == "OpenAI\n"
    (tmp_path / "config.toml").write_text('openai_base_url = "https://models.example.com"\n', encoding="utf-8")
    assert talk.repo.run(sys.executable, "-c", code, str(tmp_path)).stdout == "nobody knows\n"


def test_the_trial_leaves_no_files_among_the_skills(talk: Talk) -> None:
    skills = talk.repo.path / ".claude" / "skills"
    for name in ("home-setup", "home-repair"):
        left_out = shutil.ignore_patterns("__pycache__")
        shutil.copytree(TRY.parent.parent / name, skills / name, ignore=left_out)
    done = talk.repo.run(sys.executable, str(skills / "home-setup" / "try_model.py"), "claude", "haiku")
    assert '"use model 1"' in done.stderr
    assert list(skills.rglob("__pycache__")) == []


# What it costs


def test_a_look_that_sent_nothing_isnt_in_the_costs(talk: Talk) -> None:
    assert "nothing was sent" in talk.write("fix_dates.py")
    assert "it used nothing yet" in talk.repo.keeper("cost").stdout


def test_the_costs_show_the_trial(talk: Talk) -> None:
    try_model(talk, "codex", "gpt-6-luna")
    talk.say("use model 1")
    try_model(talk, "codex", "gpt-6-luna")
    [run] = read_runs(talk.repo)
    assert (run["step"], run["tool"], run["model"]) == ("trial", "codex", "gpt-6-luna")
    one = talk.repo.keeper("cost").stdout
    assert "\nCodex\n" in one
    assert "| Trial | 1 |" in one


# Before a commit


@pytest.fixture
def commits(talk: Talk) -> Talk:
    """
    The sweep looks at each commit, in a project where somebody chose a model.
    """
    talk.repo.configure(mode="warn", sweep={"at_commit": True, "model": "claude haiku"})
    assert talk.repo.keeper("install", ".").returncode == 0
    talk.repo.commit()
    talk.models.behave(("Canal 1", {"file": "club.md", "kind": "private", "words": "Canal 1", "why": "Home."}))
    return talk


def commit(talk: Talk, path: str) -> tuple[int, str]:
    talk.repo.write(path, "Jo Example lives at Canal 1.\n")
    done = talk.repo.try_commit()
    return done.returncode, done.stdout + done.stderr


def test_a_commit_goes_through_unread_before_the_persons_yes_and_says_so_each_time(commits: Talk) -> None:
    code, said = commit(commits, "docs/club.md")
    assert code == 0
    assert "this commit wasn't checked for private things: claude haiku hasn't had a yes" in said
    assert "would see the text: Anthropic" in said
    assert '"use model 1"' in said
    code, said = commit(commits, "docs/other.md")
    assert code == 0
    assert "this commit wasn't checked for private things: claude haiku hasn't had a yes" in said
    assert commits.models.calls() == []


def test_the_chosen_model_reads_a_commit_after_the_persons_yes(commits: Talk) -> None:
    commit(commits, "docs/club.md")
    commits.say("use model 1")
    code, said = commit(commits, "docs/other.md")
    assert code == 1
    assert "finding 1: docs/other.md" in said
    [call] = commits.models.calls()
    assert call["args"][call["args"].index("--model") + 1] == "haiku"


def test_a_yes_can_be_asked_in_a_worktree_and_given_in_the_main_folder(commits: Talk, tmp_path: Path) -> None:
    beside = tmp_path / "beside"
    commits.repo.git("worktree", "add", "-q", str(beside), "-b", "beside")
    (beside / "club.md").write_text("Jo Example lives at Canal 1.\n", encoding="utf-8")
    commits.repo.git("-C", str(beside), "add", "club.md")
    done = commits.repo.run("git", "-C", str(beside), "commit", "-q", "-m", "x")
    assert '"use model 1"' in done.stdout + done.stderr
    assert "claude haiku, read by Anthropic" in commits.say("use model 1")


def test_a_commit_by_hand_needs_no_agent_before_it_when_the_settings_name_a_model(commits: Talk) -> None:
    commits.repo.write("docs/club.md", "Jo Example lives at Canal 1.\n")
    commits.repo.git("add", "-A")
    done = start_apart(["git", "commit", "-q", "-m", "x"], commits.repo.path, commits.repo.env)
    assert done.returncode == 0
    assert '"use model 1"' in done.stdout + done.stderr
    assert commits.models.calls() == []


def test_text_that_an_agent_sends_goes_to_no_model_without_a_yes(commits: Talk) -> None:
    command = 'gh issue comment 1 --body "Jo Example lives at Canal 1."'
    told = commits.tell("PreToolUse", tool_name="Bash", tool_input={"command": command})
    assert told.get("hookSpecificOutput", {}).get("permissionDecision") != "deny"
    assert "use model 1" in json.dumps(told)
    assert commits.models.calls() == []
    commits.say("use model 1")
    told = commits.tell("PreToolUse", tool_name="Bash", tool_input={"command": command})
    assert told["hookSpecificOutput"]["permissionDecision"] == "deny"
