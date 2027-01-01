"""
The person says once that a file is fine, and isn't asked again unless it changes a lot.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import Repo
from stand_in import StandIn, find
from sweeps import Session
from who_says_it import say

SCRIPT_TEXT = "".join(f"STEP_{number} = {number}\n" for number in range(1, 9))  # eight lines, so two are a quarter
LEFTOVER = "scripts/once.py may be a leftover"


@pytest.fixture
def kiln(repo: Repo, models: StandIn) -> Session:
    """
    A project with the sweep after a reply, in which the model calls the same script a leftover each time.
    """
    models.put_first(repo.env)
    repo.configure(mode="warn", sweep={"after_reply": True})
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel here.\n")
    repo.commit()
    models.behave(find("scripts/once.py", "not-needed"))
    return Session(repo, models)


def read_settings(repo: Repo) -> dict[str, Any]:
    return json.loads((repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))


def write_in_a_reply(session: Session, path: str, text: str) -> str:
    """
    What the agent hears with the message after it.
    """
    session.ask()
    session.repo.write(path, text)
    session.finish()
    return session.ask()


# The yes


def test_a_file_that_the_person_calls_fine_is_not_pointed_at_again(kiln: Session) -> None:
    assert LEFTOVER in write_in_a_reply(kiln, "scripts/once.py", SCRIPT_TEXT)
    told = say(kiln.repo, "fine file scripts/once.py")
    assert "Fine in repo from now on: scripts/once.py" in told["agent"]
    assert "Nothing more is needed for it" in told["agent"]
    assert "Fine in repo from now on: scripts/once.py" in told["person"]
    assert list(read_settings(kiln.repo)["fine_files"]) == ["scripts/once.py"]
    other = Session(kiln.repo, kiln.models, name="s2")  # which hasn't heard of it
    (kiln.repo.path / "scripts/once.py").unlink()
    assert write_in_a_reply(other, "scripts/once.py", f"{SCRIPT_TEXT}STEP_9 = 9\n") == ""


@pytest.mark.parametrize(
    "message",
    [
        *("Fine file scripts/once.py.", ' "fine file scripts/once.py" \n', "fine file `scripts/once.py`"),
        *("fine file ./scripts/once.py", "fine file: scripts/once.py", "fine file scripts/once.py in repo"),
        *("fine file scripts/once.py in `Repo`.", 'fine file "scripts/once.py" in repo!'),
    ],
)
def test_the_yes_for_a_file_may_be_written_in_more_ways(kiln: Session, message: str) -> None:
    kiln.repo.write("scripts/once.py", SCRIPT_TEXT)
    assert "Fine in repo from now on: scripts/once.py." in say(kiln.repo, message)["person"]
    assert list(read_settings(kiln.repo)["fine_files"]) == ["scripts/once.py"]


@pytest.mark.parametrize(
    ("files", "typed"),
    [
        (["a.py", "b.py", "c.py"], "a.py, b.py and c.py"),
        (["made in june.md"], "made in june.md"),
        (["made in june.md"], "made in june.md in repo"),
        (["made in june.md", "a.py"], '"made in june.md" a.py in repo'),
        ([".env.example", "Makefile"], "files .env.example Makefile."),
        (["café.md"], "cafe\u0301.md"),
    ],
)
def test_one_yes_can_be_about_more_files_and_any_name(kiln: Session, files: list[str], typed: str) -> None:
    for file in files:
        kiln.repo.write(file, "x\n")
    said = say(kiln.repo, f"fine {'' if typed.startswith('files') else 'file '}{typed}")
    assert "Fine in repo" in said["agent"]
    assert sorted(read_settings(kiln.repo)["fine_files"]) == sorted(files)


@pytest.mark.parametrize(
    ("message", "problem"),
    [
        ("fine file scripts/gone.py", "nothing was changed: there is no file scripts/gone.py here"),
        ("fine file scripts/once.py scripts/gone.py", "nothing was changed: there is no file scripts/gone.py here"),
        ("fine file scripts", "nothing was changed: there is no file scripts here"),
        ("fine file ../names.txt", "nothing was changed: there is no file ../names.txt here"),
        ("fine file scripts/once.py in shed", "nothing was changed: this project is repo, not shed"),
    ],
)
def test_a_yes_that_does_not_fit_changes_nothing(kiln: Session, message: str, problem: str) -> None:
    kiln.repo.write("scripts/once.py", SCRIPT_TEXT)
    (kiln.repo.path.parent / "names.txt").write_text("x\n", encoding="utf-8")
    assert problem in say(kiln.repo, message)["person"]
    assert "fine_files" not in read_settings(kiln.repo)


def test_where_nothing_is_swept_it_is_a_message_like_any_other(kiln: Session) -> None:
    kiln.repo.configure(mode="warn")
    kiln.repo.write("scripts/once.py", SCRIPT_TEXT)
    assert say(kiln.repo, "fine file scripts/once.py") == {"agent": "", "person": ""}
    assert "fine_files" not in read_settings(kiln.repo)


def test_an_agent_can_not_say_it(kiln: Session) -> None:
    kiln.repo.write("my notes.md", "x\n")
    kiln.repo.env["CLAUDECODE"] = "1"
    done = kiln.repo.keeper("fine", "file", "my notes.md")
    assert done.returncode == 2
    assert 'type "fine file "my notes.md" in repo" as their whole message' in done.stderr
    kiln.repo.env["CLAUDE_CODE_EXECPATH"] = "x"
    fed = kiln.tell("UserPromptSubmit", prompt='fine file "my notes.md"')
    assert "Only the person can say this" in fed["systemMessage"]
    assert "fine_files" not in read_settings(kiln.repo)


def test_the_person_can_say_it_in_their_own_terminal(kiln: Session) -> None:
    kiln.repo.write("my notes.md", "x\n")
    done = kiln.repo.apart("fine", "file", "my notes.md")
    assert (done.returncode, done.stderr) == (0, "")
    assert "Fine in repo from now on: my notes.md." in done.stdout
    assert list(read_settings(kiln.repo)["fine_files"]) == ["my notes.md"]
    assert kiln.repo.apart("fine", "file", "gone.md").returncode == 2


@pytest.mark.parametrize("rest", ['"root_allow": ["A.md", "B.md"], "mode": "warn"', '"fine_files": {}, "mode": "warn"'])
def test_the_rest_of_the_settings_stays_as_the_person_wrote_it(kiln: Session, rest: str) -> None:
    settings = kiln.repo.path / ".home-keeper/config.json"
    settings.write_bytes(f'{{ "sweep": {{"after_reply": true}},\r\n{rest} }}'.encode())
    for file in ("a {b}.py", "c.py"):
        kiln.repo.write(file, "x\n")
        assert "Fine in repo" in kiln.repo.apart("fine", "file", file).stdout
    after = settings.read_bytes().decode()
    assert list(json.loads(after)["fine_files"]) == ["a {b}.py", "c.py"]
    assert after.startswith('{ "sweep": {"after_reply": true},\r\n')
    assert rest.partition("{}")[2] in after
    assert rest.partition("{}")[0] in after


def test_each_fine_file_gets_a_line_of_its_own_in_the_settings(kiln: Session) -> None:
    settings = kiln.repo.path / ".home-keeper/config.json"
    settings.write_bytes(b'{\n  "mode": "warn",\n  "sweep": {"after_reply": true}\n}\n')
    for file, text in (("a.py", "x\n"), ("b.py", "y\n"), ("a.py", "z\n")):
        kiln.repo.write(file, text)
        kiln.repo.apart("fine", "file", file)
    a, b = (kiln.repo.run("git", "hash-object", file).stdout.strip() for file in ("a.py", "b.py"))
    assert settings.read_text(encoding="utf-8") == (
        '{\n  "mode": "warn",\n  "sweep": {"after_reply": true},\n'
        f'  "fine_files": {{\n    "a.py": "{a}",\n    "b.py": "{b}"\n  }}\n}}\n'
    )


# Until it changes a lot


def write_again(kiln: Session, text: str, path: str = "scripts/once.py") -> str:
    """
    What a session that hasn't heard of the file gets to hear, once an agent has written it anew.
    """
    (kiln.repo.path / path).unlink(missing_ok=True)
    kiln.name += "+"
    return write_in_a_reply(kiln, path, text)


def call_it_fine(kiln: Session, text: str = SCRIPT_TEXT) -> None:
    kiln.repo.write("scripts/once.py", text)
    assert "Fine in repo" in say(kiln.repo, "fine file scripts/once.py")["agent"]


def test_an_agent_that_says_it_again_hears_that_it_was_said(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.repo.env["CLAUDECODE"] = "1"  # also when a person runs these tests
    done = kiln.repo.keeper("fine", "file", "scripts/once.py")
    assert (done.returncode, done.stdout) == (
        0,
        "home-keeper: the person said this already: scripts/once.py is fine.\n",
    )
    kiln.repo.write("scripts/two.py", SCRIPT_TEXT)
    done = kiln.repo.keeper("fine", "file", "scripts/once.py", "scripts/two.py")
    assert (done.returncode, "Only the person can say this" in done.stderr) == (2, True)


def change(lines: int) -> str:
    """
    The same script with so many of its eight lines changed.
    """
    return "".join(f"OTHER_{line}\n" for line in range(lines)) + "".join(SCRIPT_TEXT.splitlines(True)[lines:])


@pytest.mark.parametrize("is_in_git", [True, False])
def test_it_is_asked_about_again_once_a_quarter_has_changed(kiln: Session, is_in_git: bool) -> None:
    call_it_fine(kiln)
    if is_in_git:
        kiln.repo.commit()
    assert write_again(kiln, change(1)) == ""
    assert LEFTOVER in write_again(kiln, change(2))


def test_small_changes_add_up_from_the_moment_of_the_yes(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.repo.commit()
    kiln.repo.write("scripts/once.py", change(1))
    kiln.repo.commit()
    assert LEFTOVER in write_again(kiln, change(2))
    assert "Fine in repo" in say(kiln.repo, "fine file scripts/once.py")["agent"]
    assert write_again(kiln, change(3)) == ""  # one line since the last yes


@pytest.mark.parametrize("text", [f"{SCRIPT_TEXT}A\nB\n", "".join(SCRIPT_TEXT.splitlines(True)[:6])])
def test_what_is_added_or_taken_out_counts_too(kiln: Session, text: str) -> None:
    call_it_fine(kiln)
    assert LEFTOVER in write_again(kiln, text)


def test_empty_lines_and_another_order_do_not_count(kiln: Session) -> None:
    call_it_fine(kiln)
    assert write_again(kiln, "\n".join(reversed(change(1).splitlines(True)))) == ""


def test_how_much_is_a_lot_can_be_set(kiln: Session) -> None:
    call_it_fine(kiln)
    settings = read_settings(kiln.repo)
    settings["sweep"]["ask_again_at_percent"] = 50
    kiln.repo.write(".home-keeper/config.json", json.dumps(settings))
    assert write_again(kiln, change(3)) == ""
    assert LEFTOVER in write_again(kiln, change(4))


def test_the_session_that_heard_of_it_before_the_yes_hears_of_it_again(kiln: Session) -> None:
    assert LEFTOVER in write_in_a_reply(kiln, "scripts/once.py", SCRIPT_TEXT)
    assert "Fine in repo" in say(kiln.repo, "fine file scripts/once.py", session_id="s1", prompt_id="t1")["agent"]
    (kiln.repo.path / "scripts/once.py").unlink()
    kiln.finish()
    assert LEFTOVER in write_in_a_reply(kiln, "scripts/once.py", change(4))


def test_a_finding_that_waits_is_settled_by_a_yes_that_comes_first(kiln: Session) -> None:
    kiln.ask()
    kiln.repo.write("scripts/once.py", SCRIPT_TEXT)
    kiln.finish()
    told = say(kiln.repo, "fine file scripts/once.py", session_id="s1", prompt_id="t1")
    assert "Fine in repo" in told["agent"]
    assert LEFTOVER not in told["agent"]


# Another name


def test_a_renamed_file_stays_fine(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.repo.commit()
    kiln.repo.git("rm", "-q", "scripts/once.py")
    kiln.models.behave(find("tools/dates.py", "not-needed"))
    assert write_again(kiln, change(1), "tools/dates.py") == ""
    assert "tools/dates.py may be a leftover" in write_again(kiln, change(2), "tools/dates.py")


def test_a_copy_beside_it_is_another_file(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.models.behave(find("scripts/once_more.py", "not-needed"))
    assert "scripts/once_more.py may be a leftover" in write_again(kiln, change(1), "scripts/once_more.py")


# What an agent writes there itself


def test_an_entry_that_the_person_did_not_say_does_not_count_and_its_commit_waits(kiln: Session) -> None:
    kiln.repo.write("scripts/once.py", SCRIPT_TEXT)
    text = kiln.repo.run("git", "hash-object", "scripts/once.py").stdout.strip()
    settings = {**read_settings(kiln.repo), "fine_files": {"scripts/once.py": text}}
    kiln.repo.write(".home-keeper/config.json", json.dumps(settings))
    assert LEFTOVER in write_again(kiln, SCRIPT_TEXT)
    held = kiln.repo.check_staged()
    assert held.returncode == 1
    assert "the settings call scripts/once.py fine, and the person didn't say so here" in held.stdout
    assert 'type "fine file scripts/once.py in repo" as their whole message' in held.stdout
    assert "Fine in repo" in say(kiln.repo, "fine file scripts/once.py in repo")["agent"]
    assert kiln.repo.check_staged().returncode == 0
    assert write_again(kiln, change(1)) == ""


def test_what_the_person_said_is_committed_without_a_word(kiln: Session) -> None:
    call_it_fine(kiln)
    done = kiln.repo.check_staged()
    assert (done.returncode, "fine" in done.stdout) == (0, False)


def test_what_is_in_the_last_commit_counts_on_another_computer(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.repo.commit()
    kiln.repo.git("clean", "-fdxq")
    assert write_again(kiln, change(1)) == ""
    kiln.repo.write("README.md", "# Kiln Club\n")
    assert kiln.repo.check_staged().returncode == 0


def test_a_merge_that_brings_one_in_is_not_held(kiln: Session) -> None:
    kiln.repo.git("checkout", "-q", "-b", "other")
    call_it_fine(kiln)
    kiln.repo.commit()
    kiln.repo.git("checkout", "-q", "main")
    kiln.repo.write("kiln.py", "FIRST = 1\n")
    kiln.repo.commit()
    kiln.repo.git("clean", "-fdxq")  # nobody said it here
    kiln.repo.git("merge", "-q", "--no-commit", "other")
    assert kiln.repo.check_staged().returncode == 0


def test_without_a_sweep_nothing_is_held_and_the_new_entry_is_named(kiln: Session) -> None:
    kiln.repo.configure(mode="warn")
    kiln.repo.commit()
    kiln.repo.configure(mode="warn", fine_files={"README.md": "0" * 40})
    done = kiln.repo.check_staged()
    assert done.returncode == 0
    assert "new exceptions in the settings, tell the person: README.md is called fine, and the person" in done.stdout
    kiln.repo.commit()
    assert "README.md" not in kiln.repo.check_staged().stdout


def test_an_entry_that_the_person_did_say_is_not_named(kiln: Session) -> None:
    call_it_fine(kiln)
    settings = json.loads((kiln.repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    kiln.repo.configure(mode="warn", fine_files=settings["fine_files"])
    assert "is called fine" not in kiln.repo.check_staged().stdout


def test_a_looser_number_is_told_at_a_commit(kiln: Session) -> None:
    kiln.repo.configure(mode="warn", sweep={"after_reply": True, "ask_again_at_percent": 90})
    said = kiln.repo.check_staged().stdout
    assert "a file that the person called fine may change by 90%, was 25%" in said


@pytest.mark.parametrize("wrong", [["a.py"], {"a.py": True}, {"a.py": "the person said so"}, {"a.py": "HEAD:a.py"}])
def test_a_wrong_entry_is_named(repo: Repo, wrong: object) -> None:
    repo.configure(fine_files=wrong)
    done = repo.keeper("check")
    assert done.returncode == 2
    assert "fine_files must give each file Git's id of its text" in done.stderr


def test_a_damaged_record_is_as_if_nobody_said_it(kiln: Session) -> None:
    call_it_fine(kiln)
    for damage in (b"\xff", b"[]", b'{"file": 1, "text": 2, "marks": 3}'):
        for kept in (kiln.repo.path / ".home-keeper/work/fine").iterdir():
            kept.write_bytes(damage)
        assert LEFTOVER in write_again(kiln, f"{SCRIPT_TEXT}DAMAGE = {damage!r}\n")


# What isn't covered


def test_a_file_that_is_fine_can_still_hold_something_private(kiln: Session) -> None:
    call_it_fine(kiln)
    kiln.models.behave(find("scripts/once.py", "not-needed"), find("scripts/once.py", "private", "STEP_1"))
    told = write_again(kiln, SCRIPT_TEXT)
    assert "finding 1: scripts/once.py, line 1, may hold something private" in told
    assert LEFTOVER not in told


def test_the_name_of_a_file_that_git_ignores_stays_out_of_the_settings(kiln: Session) -> None:
    kiln.repo.write(".gitignore", "local/\n")
    kiln.repo.commit()
    kiln.models.behave(find("local/jo-example.md", "not-needed"))
    kiln.ask()
    kiln.write("local/jo-example.md", SCRIPT_TEXT)
    assert "only on this computer, because Git ignores it" in say(kiln.repo, "fine file local/jo-example.md")["person"]
    assert "jo-example" not in (kiln.repo.path / ".home-keeper/config.json").read_text(encoding="utf-8")
    kiln.finish()
    assert kiln.ask() == ""


def test_the_settings_hold_no_word_of_the_file(kiln: Session) -> None:
    kiln.repo.write("scripts/once.py", "PASSWORD = 'kiln-4711'\n")
    say(kiln.repo, "fine file scripts/once.py")
    kept = [file for file in (kiln.repo.path / ".home-keeper").rglob("*") if file.is_file()]
    assert len(kept) > 2
    assert not [file for file in kept if "4711" in file.read_text(encoding="utf-8")]


# What the agent and the person hear


def test_the_agent_hears_how_a_file_is_kept_or_goes(kiln: Session) -> None:
    kiln.models.behave(find("docs/my list.md", "not-needed"))
    told = write_in_a_reply(kiln, "docs/my list.md", SCRIPT_TEXT)
    assert 'type "fine file" and its path as their whole message' in told
    assert "home_keeper.py remove" in told
    assert "copy FILE" in told


def test_a_commit_says_how_a_file_is_kept(kiln: Session) -> None:
    kiln.repo.configure(mode="warn", sweep={"after_reply": True, "at_commit": True})
    kiln.ask()
    kiln.models.behave(find("scripts/new.py", "not-needed"))
    kiln.repo.write("scripts/new.py", SCRIPT_TEXT)
    kiln.repo.git("add", "-A")
    assert 'type "fine file" and its path as their whole message' in kiln.repo.apart("check", "--staged").stdout


def test_a_commit_leaves_out_a_file_that_is_fine(kiln: Session) -> None:
    kiln.repo.configure(mode="warn", sweep={"after_reply": True, "at_commit": True})
    kiln.ask()
    call_it_fine(kiln)
    kiln.repo.git("add", "-A")
    done = kiln.repo.apart("check", "--staged")
    assert "scripts/once.py" in str(kiln.models.calls()[-1])
    assert (done.returncode, "scripts/once.py" in done.stdout) == (0, False)


def test_the_agent_hears_that_the_yes_is_over(kiln: Session) -> None:
    kiln.models.behave(find("scripts/once.py", "not-needed"), find("scripts/other.py", "not-needed"))
    call_it_fine(kiln)
    kiln.ask()
    kiln.repo.write("scripts/once.py", change(2))
    kiln.repo.write("scripts/other.py", SCRIPT_TEXT)
    kiln.finish()
    told = kiln.ask()
    over = "The person called this file fine, and a lot of it has changed since, so ask them again."
    assert "scripts/other.py may be a leftover" in told
    assert told.count(over) == 1
