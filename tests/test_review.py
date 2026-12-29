"""
The review: finished code is looked at before an agent pushes it, and code that isn't pushed after a while.

Every push here goes to a bare repo in the test's own folder.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from before_the_split import COPY, install_the_single_file
from conftest import Repo, read_answer, start_apart
from programs import NEEDS_LINKS
from windows import add_worktree

REVIEWS = ".home-keeper/work/reviews"


def write_code(repo: Repo, path: str, lines: int, start: int = 0) -> None:
    repo.write(path, "".join(f"step_{number} = {number}\n" for number in range(start, start + lines)))


def ask_git(repo: Repo, *args: str) -> str:
    return repo.run("git", *args).stdout.strip()


def switch_on(repo: Repo, **changes: object) -> None:
    repo.configure(mode="warn", review={"before_push": True, **changes})


@pytest.fixture(autouse=True)
def home(repo: Repo) -> Path:
    """
    The home folder of a person who has no skills yet.
    """
    folder = repo.path.parent / "home"
    folder.mkdir()
    repo.set_home(folder)
    return folder


@pytest.fixture
def shed(repo: Repo) -> Repo:
    """
    A project with the review on, a server that has all of it, and a new branch without anything on it.
    """
    server = repo.path.parent / "server.git"
    repo.run("git", "init", "-q", "--bare", str(server))
    switch_on(repo)
    repo.write("AGENTS.md", "# Shed\n")
    write_code(repo, "shed.py", 3)
    repo.commit()
    repo.git("remote", "add", "origin", str(server))
    repo.git("push", "-q", "-u", "origin", "main")
    repo.git("checkout", "-q", "-b", "shelf")
    return repo


def ask(repo: Repo, command: str = "git push -u origin HEAD", **more: object) -> dict[str, Any]:
    """
    What the hook answers when an agent is about to run this command. Empty when it has nothing to say.
    """
    told = {"session_id": "s1", "tool_name": "Bash", "tool_input": {"command": command}, **more}
    return repo.tell("PreToolUse", **told)


def why_not(answer: dict[str, Any]) -> str:
    assert answer, "it was let through without a word"
    output = answer["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    return output["permissionDecisionReason"]


def what_it_says(answer: dict[str, Any]) -> str:
    """
    The line that goes with a push that is let through.
    """
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    assert answer["systemMessage"] in answer["hookSpecificOutput"]["additionalContext"]
    return answer["systemMessage"]


def start_helper(home: Path, name: str, session: str = "s1", tool: str = "claude") -> Path:
    """
    The record that Claude Code or Codex begins when an agent starts one of its own, with only what is read here.
    """
    now = datetime.now(timezone.utc)
    when = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if tool == "claude":
        record = home / f".claude/projects/-shed/{session}/subagents/agent-{name}.jsonl"
        first = {"type": "user", "timestamp": when, "isSidechain": True, "sessionId": session, "agentId": name}
        about = {"agentType": "general-purpose", "requestShape": "background"}
    else:
        record = home / f".codex/sessions/{now:%Y/%m/%d}/rollout-{now:%Y-%m-%dT%H-%M-%S}-{name}.jsonl"
        meta = {"id": name, "session_id": session, "parent_thread_id": session, "timestamp": when}
        first = {"type": "session_meta", "timestamp": when, "payload": {**meta, "thread_source": "subagent"}}
        about = {}
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(first) + "\n", encoding="utf-8")
    if about:
        record.with_suffix(".meta.json").write_text(json.dumps(about), encoding="utf-8")
    else:
        end_codex_turn(record, "task_started")
    return record


def end_codex_turn(record: Path, how: str = "task_complete") -> None:
    with record.open("a", encoding="utf-8") as lines:
        lines.write(json.dumps({"type": "event_msg", "payload": {"type": how, "turn_id": "t9"}}) + "\n")


def finish_helper(record: Path) -> None:
    if ".codex" in record.parts:
        end_codex_turn(record)
        return
    about = record.with_suffix(".meta.json")
    kept = json.loads(about.read_text(encoding="utf-8"))
    about.write_text(json.dumps({**kept, "finished": True}), encoding="utf-8")


def let_a_helper_review(home: Path, session: str = "s1", tool: str = "claude") -> None:
    finish_helper(start_helper(home, "a1", session, tool))


# An agent pushes


def test_an_agents_push_with_new_code_is_turned_back_once(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    reason = why_not(ask(shed))
    assert "12 changed lines of code" in reason
    assert "home_keeper.py review done" in reason
    said = what_it_says(ask(shed))
    assert "12 changed lines of code" in said
    assert "\n" not in said
    assert ask(shed) == {}


def test_without_a_yes_nothing_is_reviewed(shed: Repo) -> None:
    shed.configure(mode="warn")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    assert ask(shed) == {}


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push origin shelf",
        "git push --force-with-lease origin +shelf:main",
        "git push origin HEAD:refs/heads/other",
        "git push --follow-tags",
        "git push --all origin",
        "git push origin not-there-yet",
        'git push origin "$(git branch --show-current)"',
        "git -c core.pager=cat push",
        "cd .. && git -C repo push",
        "GIT_SSH_COMMAND=ssh git push 2>&1 | tail -5",
        "if true; then git push; fi",
        "timeout 60 git push",
        "env -u A git push",
        "npm test && git push",
        'bash -c "git push"',
        "git send",
        "git shipit",
        "gh pr create --title Shelf --body Done",
        "gh repo create shed --private --source=. --push",
        "glab mr create --fill",
    ],
)
def test_a_push_is_known_in_many_forms(shed: Repo, command: str) -> None:
    shed.git("config", "alias.send", "push -u")
    shed.git("config", "alias.shipit", '!git fetch && git push origin "$@"')
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed, command))


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git push --dry-run",
        "git push -n origin shelf",
        "git push --tags",
        "git push origin --tags",
        "git push origin v1",
        "git push origin tag v1",
        "git push origin refs/tags/v1",
        "git push origin --delete old",
        "git push -d origin old",
        "git push origin :old",
        "git push origin main",  # another branch, without anything new
        "git stash push",
        "git push --help",
        "git log --grep push",
        'git commit --allow-empty -m "Explain git push"',
        "echo git push",
        "grep -rn git push docs",
        "gh pr create --head shelf --title Shelf",
        "gh pr view",
        "glab mr create --title Shelf",
    ],
)
def test_a_command_that_sends_no_new_code_is_no_push(shed: Repo, command: str) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.git("tag", "v1")
    assert ask(shed, command) == {}


def test_code_that_the_same_command_commits_counts_too(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    write_code(shed, "shed.py", 5)
    assert ask(shed) == {}  # nothing of it is in a commit
    assert "14 changed lines" in why_not(ask(shed, 'git add -A && git commit -m "Add a shelf" && git push'))


def test_another_branch_that_is_pushed_is_the_one_that_counts(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.git("checkout", "-q", "-b", "door", "main")
    assert ask(shed) == {}
    assert "12 changed lines" in why_not(ask(shed, "git push origin shelf"))


def test_the_settings_of_the_repo_that_is_pushed_count(shed: Repo) -> None:
    other = shed.path.parent / "other"
    shed.run("git", "init", "-q", str(other))
    assert ask(shed, f"git -C {other} push") == {}


def test_each_session_is_turned_back_once(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    why_not(ask(shed, session_id="s2"))  # the first one may have been closed before it got to a review
    what_it_says(ask(shed, session_id="s2", agent_id="helper"))


def test_when_nothing_can_be_kept_the_push_goes_ahead(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.write(".home-keeper/work", "in the way")
    said = what_it_says(ask(shed))
    assert "without a review" in said
    assert "\n" not in said


def test_when_the_settings_are_broken_the_push_goes_ahead(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.write(".home-keeper/config.json", "{")
    assert "nobody looked" in what_it_says(ask(shed))


# What counts as code


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("NOTES.md", "# Notes\n\nPaint the door.\n"),
        ("docs/plan.txt", "Paint the door.\n"),
        ("package-lock.json", '{"lockfileVersion": 3}\n'),
        ("uv.lock", "version = 1\n"),
        ("settings.yaml", "colour: green\n"),
        ("vendor/paint.py", "coats = 2\n"),  # ignored in the settings
        (".agents/skills/paint/mix.py", "coats = 2\n"),
        (".claude/skills/paint/mix.py", "coats = 2\n"),
        (".specify/scripts/new.sh", "echo new\n"),
        ("dist/app.min.js", "let a=1\n"),
        ("client.py", "# Code generated by paint. DO NOT EDIT.\ncoats = 2\n"),
        ("schema.ts", "/** @generated */\nexport const coats = 2\n"),
        ("proto/paint_pb2.py", "coats = 2\n"),  # by what .gitattributes says
        ("blank.py", "\n\n\n"),
        ("picture.png", "\0\1\2"),
    ],
)
def test_what_is_no_code_starts_no_review(shed: Repo, path: str, text: str) -> None:
    shed.write(".gitattributes", "proto/** linguist-generated\n*.gitattributes linguist-generated\n")
    shed.write(path, text)
    shed.commit()
    assert ask(shed) == {}


def test_lines_that_went_count_too_and_a_move_does_not(shed: Repo) -> None:
    shed.git("mv", "shed.py", "barn.py")
    shed.commit()
    assert ask(shed) == {}
    write_code(shed, "barn.py", 2)
    shed.commit()
    assert "1 changed line of code" in why_not(ask(shed))


def test_a_merge_of_the_main_branch_brings_no_code_of_its_own(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.git("checkout", "-q", "main")
    write_code(shed, "roof.py", 30)
    shed.commit()
    shed.git("push", "-q")
    shed.git("checkout", "-q", "shelf")
    shed.git("merge", "-q", "--no-edit", "main")
    reason = why_not(ask(shed))
    assert "12 changed lines" in reason
    assert ask_git(shed, "merge-base", "HEAD", "origin/main")[:12] in reason


# How far a review got


def run_as_agent(repo: Repo, *args: str, session: str = "s1") -> subprocess.CompletedProcess[str]:
    return repo.keeper(*args, env={"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": session})


def review(repo: Repo, *args: str, session: str = "s1") -> str:
    done = run_as_agent(repo, "review", *args, session=session)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


@pytest.fixture
def reviewed(shed: Repo, home: Path) -> Repo:
    """
    Twelve lines that were reviewed after a push was turned back.
    """
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    let_a_helper_review(home)
    assert "12 changed lines" in review(shed, "done")
    return shed


def test_what_was_reviewed_goes_out(reviewed: Repo) -> None:
    assert ask(reviewed) == {}
    assert ask(reviewed, session_id="s2") == {}


def test_only_what_is_new_since_the_review_counts(reviewed: Repo) -> None:
    before = ask_git(reviewed, "rev-parse", "HEAD")[:12]
    write_code(reviewed, "shelf.py", 15)
    reviewed.commit()
    reason = why_not(ask(reviewed))
    assert "3 changed lines" in reason
    assert f"git diff {before}" in reason


def test_a_fix_that_the_review_asked_for_is_part_of_it(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    let_a_helper_review(home)
    write_code(shed, "shelf.py", 14)
    shed.commit()
    review(shed, "done")
    assert ask(shed) == {}


def test_the_mark_holds_after_a_rebase_and_an_amend(reviewed: Repo) -> None:
    reviewed.git("checkout", "-q", "main")
    write_code(reviewed, "roof.py", 30)
    reviewed.commit()
    reviewed.git("push", "-q")
    reviewed.git("checkout", "-q", "shelf")
    reviewed.git("rebase", "-q", "main")
    assert ask(reviewed) == {}
    reviewed.git("commit", "-q", "--amend", "--no-verify", "-m", "Add a shelf")
    assert ask(reviewed) == {}
    write_code(reviewed, "shelf.py", 13)
    reviewed.git("commit", "-q", "-a", "--amend", "--no-verify", "-m", "Add a longer shelf")
    assert "1 changed line of code" in why_not(ask(reviewed))


def test_the_mark_holds_on_another_branch_and_in_another_worktree(reviewed: Repo) -> None:
    place = add_worktree(reviewed)
    assert ask(reviewed, cwd=str(place)) == {}
    reviewed.git("checkout", "-q", "-b", "picked", "main")
    reviewed.git("cherry-pick", "shelf")
    assert ask(reviewed) == {}


def test_the_mark_holds_for_a_squash(reviewed: Repo, home: Path) -> None:
    write_code(reviewed, "door.py", 5)
    reviewed.commit()
    why_not(ask(reviewed))
    let_a_helper_review(home)
    review(reviewed, "done")
    reviewed.git("checkout", "-q", "main")
    reviewed.git("merge", "-q", "--squash", "shelf")
    reviewed.commit()
    assert ask(reviewed) == {}


def test_code_that_was_reviewed_before_its_commit_counts(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    command = "git add -A && git commit -m x && git push"
    why_not(ask(shed, command))
    let_a_helper_review(home)
    review(shed, "done")
    assert ask(shed, command) == {}
    shed.commit()
    assert ask(shed) == {}


def test_a_review_is_only_done_after_it_was_asked_for(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    done = run_as_agent(shed, "review", "done")
    assert done.returncode == 2
    assert "home_keeper.py review" in done.stderr
    why_not(ask(shed))


def test_a_word_of_the_agent_alone_is_told_at_the_push(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    assert "the push will say so" in review(shed, "done")
    said = what_it_says(ask(shed))
    assert "12 changed lines of code" in said
    assert "the agent says that they were reviewed" in said
    assert "\n" not in said
    shed.git("push", "-q", "origin", "shelf")
    assert ask(shed) == {}


def test_only_the_lines_without_a_seen_review_are_told(reviewed: Repo) -> None:
    write_code(reviewed, "door.py", 5)
    command = "git add -A && git commit -m x && git push"
    why_not(ask(reviewed, command))
    review(reviewed, "done")
    assert "5 changed lines of code" in what_it_says(ask(reviewed, command))


def test_an_agent_that_still_reviews_when_it_is_called_done_is_told(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    start_helper(home, "a1")
    review(shed, "done")
    assert "the agent says that they were reviewed" in what_it_says(ask(shed))


def test_old_code_in_a_project_without_a_server_never_counts(repo: Repo) -> None:
    switch_on(repo)
    write_code(repo, "shed.py", 700)
    repo.commit()
    assert "nothing waits" in review(repo).lower()
    write_code(repo, "shelf.py", 12)
    repo.commit()
    assert "12 changed lines" in review(repo)


def test_no_copy_of_the_code_is_kept(reviewed: Repo) -> None:
    kept = "".join(file.read_text(encoding="utf-8") for file in (reviewed.path / REVIEWS).iterdir())
    assert "step_" not in kept
    assert "shelf" not in kept


def test_a_review_from_before_the_key_still_counts(reviewed: Repo) -> None:
    lines = [f"shelf.py\0+step_{number} = {number}".encode() for number in range(12)]
    old = [hashlib.blake2b(line, digest_size=6).hexdigest() for line in lines]
    for file in (reviewed.path / REVIEWS).iterdir():
        kept = json.loads(file.read_text(encoding="utf-8"))
        assert not set(old) & set(kept[-1])  # no line can be guessed from what is kept
        file.write_text(json.dumps([*kept[:-1], old]), encoding="utf-8")
    assert ask(reviewed) == {}


@pytest.mark.parametrize(
    ("how_far", "said"),
    [
        ("an agent finished it", ""),
        ("another skill began it", ""),
        ("the agent says so", "the agent says that they were reviewed"),
        ("it was asked for", "without a finished review"),
        ("it went out without one", ""),
    ],
)
def test_a_review_that_the_single_file_wrote_down_still_counts(shed: Repo, home: Path, how_far: str, said: str) -> None:
    """
    That is the script from before the split. It does everything up to the last push here.
    """
    install_the_single_file(shed)

    def tell_before(**more: object) -> dict[str, Any]:
        event = shed.describe("PreToolUse", {"session_id": "s1", **more})
        return read_answer(shed.run(sys.executable, COPY, "hook", stdin=event))

    def ask_before() -> dict[str, Any]:
        return tell_before(tool_name="Bash", tool_input={"command": "git push -u origin HEAD"})

    write_code(shed, "shelf.py", 12)
    shed.commit()
    if how_far == "another skill began it":
        assert tell_before(tool_name="Skill", tool_input={"skill": "code-review"}) == {}
        let_a_helper_review(home)
    else:
        assert "12 changed lines of code" in why_not(ask_before())
    if how_far == "it went out without one":
        assert "without a finished review" in what_it_says(ask_before())
    if how_far == "an agent finished it":
        let_a_helper_review(home)
    if how_far in ("an agent finished it", "the agent says so"):
        environment = {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s1"}
        done = shed.run(sys.executable, COPY, "review", "done", env=environment)
        assert "12 changed lines" in done.stdout
    assert shed.keeper("install", ".").returncode == 0
    answer = ask(shed)
    assert said in what_it_says(answer) if said else answer == {}


@NEEDS_LINKS
def test_a_review_is_kept_while_another_hook_removes_an_old_one(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    (shed.path / REVIEWS).mkdir(parents=True, exist_ok=True)
    (shed.path / REVIEWS / "1.json").symlink_to("gone.json")  # it is listed, and gone once it is looked at
    assert "code that nobody reviewed" in why_not(ask(shed))


def test_a_line_that_comes_back_after_its_push_is_new(reviewed: Repo) -> None:
    reviewed.git("push", "-q", "origin", "shelf")
    with (reviewed.path / "shelf.py").open("a", encoding="utf-8") as file:
        file.write("step_3 = 3\n")
    reviewed.commit()
    assert "1 changed line of code" in why_not(ask(reviewed))


# What the agent is told to do


def read_steps(reason: str) -> list[str]:
    return [line for line in reason.splitlines() if line[:1].isdigit()]


def test_the_projects_own_review_skill_goes_first(shed: Repo, home: Path) -> None:
    (home / ".claude/skills/code-review").mkdir(parents=True)
    (home / ".claude/skills/code-review/SKILL.md").write_text("Review it.\n", encoding="utf-8")
    shed.write(".claude/skills/review/SKILL.md", "Review it.\n")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    steps = read_steps(why_not(ask(shed)))
    assert "Read .claude/skills/review/SKILL.md and follow it" in steps[0]
    assert ask_git(shed, "rev-parse", "main")[:12] in steps[0]
    assert "clearly breaks a rule" in steps[1]
    assert "clearly better way" in steps[2]
    assert "review done" in steps[3]


def test_a_skill_of_the_persons_own_is_used_when_the_project_has_none(shed: Repo, home: Path) -> None:
    skill = home / ".claude/skills/code-review/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("Review it.\n", encoding="utf-8")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    assert f"Read {skill} and follow it" in why_not(ask(shed))


def test_without_a_review_skill_only_the_question_of_home_best_is_asked(shed: Repo) -> None:
    shed.write(".agents/skills/home-best/SKILL.md", "Decide.\n")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    steps = read_steps(why_not(ask(shed)))
    assert len(steps) == 2
    assert ".agents/skills/home-best/SKILL.md" in steps[0]
    assert "review done" in steps[1]


def test_setup_can_see_if_there_is_a_review_skill(repo: Repo) -> None:
    repo.configure(mode="warn")
    repo.commit()
    assert "no review skill" in review(repo, "status")
    assert not (repo.path / REVIEWS).exists()
    repo.write(".agents/skills/code-review/SKILL.md", "Review it.\n")
    assert ".agents/skills/code-review/SKILL.md" in review(repo, "status")


def test_the_status_says_what_waits_and_starts_nothing(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    assert "12 changed lines" in review(shed, "status")
    assert "review done" in why_not(ask(shed))


def test_what_a_review_used_goes_into_the_costs(reviewed: Repo) -> None:
    runs = reviewed.read_runs()
    assert [(run["step"], run["session"]) for run in runs] == [("held push", "s1"), ("review", "s1")]
    assert runs[1]["since"] <= runs[0]["when"] <= runs[1]["when"]


# Code that isn't pushed


def commit_at(repo: Repo, days_ago: float) -> None:
    when = f"{int(time.time() - days_ago * 86400)} +0000"
    repo.git("add", "-A")
    repo.run("env", f"GIT_AUTHOR_DATE={when}", "git", "commit", "-q", "--no-verify", "-m", "x")


def commit_as_agent(repo: Repo) -> str:
    done = run_as_agent(repo, "check", "--staged")
    assert done.returncode == 0
    return done.stdout


def test_an_agents_commit_says_when_500_lines_have_piled_up(shed: Repo) -> None:
    write_code(shed, "shelf.py", 300)
    shed.git("add", "-A")
    assert commit_as_agent(shed) == ""
    shed.commit()
    write_code(shed, "door.py", 200)
    shed.git("add", "-A")
    said = commit_as_agent(shed)
    assert "500 changed lines of code" in said
    assert "home_keeper.py review`" in said
    assert commit_as_agent(shed) == ""  # once a day is enough


def test_an_agents_commit_says_when_code_waited_a_day(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    commit_at(shed, days_ago=0.9)
    write_code(shed, "door.py", 5)
    shed.git("add", "-A")
    assert commit_as_agent(shed) == ""
    shed.commit()
    write_code(shed, "roof.py", 5)
    commit_at(shed, days_ago=1.1)
    write_code(shed, "wall.py", 5)
    shed.git("add", "-A")
    assert "27 changed lines of code" in commit_as_agent(shed)


def test_both_numbers_are_settings_and_0_switches_one_off(shed: Repo) -> None:
    switch_on(shed, after_days=0, after_lines=10)
    shed.commit()
    write_code(shed, "shelf.py", 9)
    commit_at(shed, days_ago=9)
    shed.git("add", "-A")
    assert commit_as_agent(shed) == ""
    write_code(shed, "shelf.py", 10)
    shed.git("add", "-A")
    assert "10 changed lines of code" in commit_as_agent(shed)


def test_a_person_who_commits_is_told_nothing(shed: Repo) -> None:
    write_code(shed, "shelf.py", 600)
    shed.git("add", "-A")
    assert shed.apart("check", "--staged").stdout == ""


def start_session(repo: Repo, **more: object) -> str:
    """
    What the agent is told when the person starts a session.
    """
    event = {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": str(repo.path), **more}
    done = repo.apart("hook", stdin=json.dumps(event))
    assert (done.returncode, done.stderr) == (0, "")
    return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout else ""


def test_a_session_hears_of_a_missing_skill_and_of_code_that_waits(shed: Repo) -> None:
    switch_on(shed, after_lines=10)
    settings = json.loads((shed.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    shed.configure(**{**settings, "setup": {"done": True, "skill_sets": []}})
    text = "---\nname: paint\ndescription: It helps.\n---\n\nCall the Skill tool with `sand`.\n"
    shed.write(".agents/skills/paint/SKILL.md", text)
    write_code(shed, "shelf.py", 12)
    shed.commit()
    said = start_session(shed)
    assert "the skill sand isn't here, and paint needs it" in said
    assert "12 changed lines of code" in said


def test_a_new_session_hears_that_code_waits(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    commit_at(shed, days_ago=3)
    assert start_session(shed, agent_id="helper") == ""
    said = start_session(shed)
    assert "12 changed lines of code" in said
    assert "3 days" in said
    assert start_session(shed, session_id="s2") == ""


def test_a_new_session_hears_nothing_when_all_is_reviewed(reviewed: Repo) -> None:
    switch_on(reviewed, after_lines=10)
    assert start_session(reviewed) == ""


# A review that another skill does


def use_skill(repo: Repo, skill: str, **more: object) -> None:
    assert repo.tell("PreToolUse", session_id="s1", tool_name="Skill", tool_input={"skill": skill, **more}) == {}


def test_a_review_that_another_skill_just_did_counts(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    use_skill(shed, "some-plugin:code-review")
    let_a_helper_review(home)
    shed.commit()
    assert ask(shed) == {}


def test_a_review_that_the_person_asked_for_counts(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.tell("UserPromptSubmit", session_id="s1", prompt="/code-review main")
    let_a_helper_review(home)
    assert ask(shed) == {}


def test_a_review_in_codex_counts(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    ask(shed, "sed -n 1,200p .agents/skills/code-review/SKILL.md", turn_id="t1")
    let_a_helper_review(home, tool="codex")
    assert ask(shed, turn_id="t2") == {}


def test_a_review_that_only_began_does_not_count(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    use_skill(shed, "code-review")
    assert "12 changed lines" in review(shed, "status")
    reason = why_not(ask(shed))
    assert "12 changed lines" in reason
    assert "began" in reason
    assert not read_steps(reason)
    assert "without a finished review" in what_it_says(ask(shed))


def test_a_review_without_an_agent_of_its_own_needs_a_word_and_is_told(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    use_skill(shed, "code-review")
    why_not(ask(shed))
    review(shed, "done")
    assert "the agent says that they were reviewed" in what_it_says(ask(shed))


def test_a_finished_review_counts_wherever_somebody_looks(hooked: Repo, home: Path) -> None:
    write_code(hooked, "shelf.py", 600)
    hooked.commit()
    use_skill(hooked, "code-review")
    let_a_helper_review(home)
    assert start_session(hooked, session_id="s2") == ""
    assert "nothing" in review(hooked, "status")
    assert push(hooked, "origin", "shelf") == ""


def test_a_person_who_pushes_after_a_finished_review_hears_nothing(hooked: Repo, home: Path) -> None:
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    use_skill(hooked, "code-review")
    let_a_helper_review(home)
    assert push(hooked, "origin", "shelf") == ""


def test_a_review_that_began_twice_counts_once(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    use_skill(shed, "code-review")
    use_skill(shed, "code-review")
    let_a_helper_review(home)
    assert "nothing" in review(shed, "status")
    with (shed.path / "shelf.py").open("a", encoding="utf-8") as file:
        file.write("step_3 = 3\n")
    shed.commit()
    assert "1 changed line of code" in why_not(ask(shed))


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_a_review_with_an_agent_still_at_work_does_not_count_yet(shed: Repo, home: Path, tool: str) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    use_skill(shed, "code-review")
    first, second = (start_helper(home, name, tool=tool) for name in ("a1", "a2"))
    finish_helper(first)
    assert "began" in why_not(ask(shed))
    finish_helper(second)
    assert ask(shed) == {}


def test_an_agent_from_before_the_review_or_of_another_conversation_finishes_nothing(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    before = start_helper(home, "a1")
    use_skill(shed, "code-review")
    finish_helper(before)
    finish_helper(start_helper(home, "a2", session="s2"))
    assert "began" in why_not(ask(shed))


@pytest.mark.parametrize(
    ("event", "more"),
    [
        ("PreToolUse", {"tool_name": "Skill", "tool_input": {"skill": "tdd"}}),
        ("PreToolUse", {"tool_name": "Skill", "tool_input": {"skill": "code-review", "args": "pull request 12"}}),
        ("UserPromptSubmit", {"prompt": "Was the code-review done?"}),
        ("PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "cat .claude/skills/code-review/SKILL.md"}}),
    ],
)
def test_what_only_looks_like_a_review_does_not_count(shed: Repo, event: str, more: dict[str, Any]) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.tell(event, session_id="s1", **more)
    why_not(ask(shed))


def test_the_skill_that_a_review_was_asked_with_marks_nothing_itself(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed))
    use_skill(shed, "code-review")
    assert "without a finished review" in what_it_says(ask(shed))


def test_fixes_after_such_a_review_only_need_a_word(shed: Repo, home: Path) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    use_skill(shed, "code-review")
    let_a_helper_review(home)
    write_code(shed, "shelf.py", 14)
    shed.commit()
    reason = why_not(ask(shed))
    assert "2 changed lines" in reason
    assert "only what that review asked for" in reason
    assert not read_steps(reason)
    review(shed, "done")
    assert ask(shed) == {}


# A person pushes by hand


def push(repo: Repo, *args: str, by_hand: bool = True) -> str:
    """
    A real push, to the bare repo, and what is said with it.
    """
    command = ["git", "push", "-q", *args]
    done = start_apart(command, repo.path, repo.env) if by_hand else repo.run(*command, env={"CLAUDECODE": "1"})
    assert done.returncode == 0, done.stderr
    return done.stderr


@pytest.fixture
def hooked(shed: Repo) -> Repo:
    assert shed.keeper("install", str(shed.path)).returncode == 0
    return shed


def test_a_person_who_pushes_gets_one_reminder(hooked: Repo) -> None:
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    said = push(hooked, "origin", "shelf")
    assert "12 changed lines of code" in said
    assert len(said.splitlines()) == 1
    assert push(hooked, "origin", "shelf:other") == ""


def test_a_push_by_hand_that_the_server_refuses_leaves_the_code_to_review(hooked: Repo) -> None:
    hooked.write("../server.git/hooks/pre-receive", "#!/bin/sh\nexit 1\n")
    (hooked.path / "../server.git/hooks/pre-receive").chmod(0o755)
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    done = start_apart(["git", "push", "-q", "origin", "shelf"], hooked.path, hooked.env)
    assert done.returncode != 0
    assert "12 changed lines of code" in done.stderr
    assert "12 changed lines" in why_not(ask(hooked))


def test_a_person_who_pushes_reviewed_code_a_tag_or_notes_hears_nothing(hooked: Repo, home: Path) -> None:
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    hooked.git("tag", "v1")
    assert push(hooked, "origin", "v1") == ""
    why_not(ask(hooked))
    let_a_helper_review(home)
    review(hooked, "done")
    assert push(hooked, "origin", "shelf") == ""
    assert push(hooked, "origin", "--delete", "shelf") == ""


def test_a_person_who_pushes_what_an_agent_only_called_reviewed_gets_a_line(hooked: Repo) -> None:
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    why_not(ask(hooked))
    review(hooked, "done")
    said = push(hooked, "origin", "shelf")
    assert "the agent says that they were reviewed" in said
    assert len(said.splitlines()) == 1


def test_a_push_by_an_agent_that_was_not_known_as_one_says_so(hooked: Repo) -> None:
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    said = push(hooked, "origin", "shelf", by_hand=False)
    assert "Tell the person" in said


def test_the_push_goes_on_whatever_happens_to_home_keeper(hooked: Repo) -> None:
    hooked.write(".home-keeper/config.json", "{")
    write_code(hooked, "shelf.py", 12)
    hooked.commit()
    push(hooked, "origin", "shelf")
    hooked.write(".home-keeper/home_keeper.py", "raise SystemExit(1)  # an older one, without check --push\n")
    push(hooked, "origin", "shelf:other")
    (hooked.path / ".home-keeper/home_keeper.py").unlink()
    push(hooked, "origin", "shelf:third")


def test_somebody_elses_push_hook_stays_and_still_gets_its_input(shed: Repo) -> None:
    hook = shed.path / ".git/hooks/pre-push"
    shed.write(".git/hooks/pre-push", "#!/bin/sh\ncat > seen.txt\n")
    hook.chmod(0o755)
    told = shed.keeper("install", str(shed.path)).stdout
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\ncat > seen.txt\n"
    line = next(line.strip() for line in told.splitlines() if "check --push" in line)
    shed.write(".git/hooks/pre-push", f"#!/bin/sh\n{line}\ncat > seen.txt\n")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    assert "12 changed lines of code" in push(shed, "origin", "shelf")
    assert "refs/heads/shelf" in (shed.path / "seen.txt").read_text(encoding="utf-8")


def test_the_push_hook_only_comes_with_the_review(repo: Repo) -> None:
    repo.keeper("install", str(repo.path))
    assert not (repo.path / ".git/hooks/pre-push").exists()


# The settings


def test_switching_the_review_off_is_named_at_the_commit(shed: Repo) -> None:
    rules = {"on_save": False, "on_commit": False}
    shed.configure(mode="warn", rules=rules, review={"before_push": True})
    shed.commit()
    shed.configure(mode="warn", rules=rules)
    shed.git("add", "-A")
    assert "review.before_push is off" in shed.keeper("check", "--staged").stdout


def test_an_unknown_setting_of_the_review_is_an_error(repo: Repo) -> None:
    repo.configure(review={"before_pushing": True})
    assert "before_pushing" in repo.keeper("check").stderr


# What could go wrong


def test_the_first_commit_of_a_new_project_counts(repo: Repo) -> None:
    switch_on(repo)
    assert "nothing" in review(repo, "status")
    write_code(repo, "shed.py", 12)
    repo.commit()
    assert "12 changed lines" in review(repo, "status")


def test_a_commit_never_stops_because_of_the_review(shed: Repo) -> None:
    write_code(shed, "shelf.py", 600)
    shed.git("add", "-A")
    shed.write(".home-keeper/work", "in the way")
    assert commit_as_agent(shed) == ""


def test_odd_names_and_lines_are_read_as_they_are(shed: Repo, home: Path) -> None:
    shed.write('a "b" c.py', "one = 1\n--- a/x.md\n+++ b/x.md\n@@ -1 +1 @@\n")
    shed.write("tür\tfarbe.py", "two = 2\r\nthree = 3")
    shed.commit()
    shed.write('a "b" c.py', "one = 1\n")
    shed.commit()
    assert "9 changed lines" in why_not(ask(shed))
    let_a_helper_review(home)
    review(shed, "done")
    assert ask(shed) == {}


def test_settings_of_git_do_not_change_what_is_read(shed: Repo) -> None:
    for name, value in (("diff.noprefix", "true"), ("diff.external", "false"), ("log.showSignature", "true")):
        shed.git("config", name, value)
    shed.git("config", "diff.context", "7")
    shed.git("config", "color.ui", "always")
    write_code(shed, "shelf.py", 12)
    write_code(shed, "shed.py", 5)
    shed.commit()
    assert "14 changed lines" in why_not(ask(shed))
