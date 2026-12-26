from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Repo


@pytest.fixture
def names(repo: Repo) -> Path:
    """
    A list of made-up private names, outside the repo, with the names rule on in warn mode.
    """
    path = repo.path.parent / "names.txt"
    path.write_text("# Names that stay out\nBlue Heron\nAna\n", encoding="utf-8")
    repo.git("config", "home-keeper.names", str(path))
    repo.configure(mode="warn", rules={"names": True})
    repo.commit()
    return path


def test_a_commit_that_adds_a_name_waits_in_warn_mode_too(repo: Repo, names: Path) -> None:
    repo.write("app.py", "one = 1\nowner = 'Blue Heron'\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "app.py line 2" in done.stdout
    assert "line 2 of the list" in done.stdout
    assert "Heron" not in done.stdout


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ({"app.py": "# Blue Heron, one\n"}, {"app.py": "# Blue Heron, two\nmore = 1\n"}),
        ({"app.py": "# Blue Heron\n", "b.py": "b = 1\n"}, {"app.py": "a = 1\n", "b.py": "# Blue Heron\n"}),
    ],
    ids=["on a line that was edited", "moved to another file"],
)
def test_a_name_that_was_already_there_blocks_nothing(
    repo: Repo, names: Path, before: dict[str, str], after: dict[str, str]
) -> None:
    for path, text in before.items():
        repo.write(path, text)
    repo.commit()
    for path, text in after.items():
        repo.write(path, text)
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_only_the_new_place_is_named_when_the_name_was_there_before(repo: Repo, names: Path) -> None:
    repo.write("app.py", "# Blue Heron\n")
    repo.commit()
    repo.write("app.py", "# Blue Heron\n\n# Ask Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "app.py line 3" in done.stdout
    assert "line 1" not in done.stdout


@pytest.mark.parametrize(
    "text",
    [
        "blue heron",
        "BLUE-HERON",
        "blue_heron",
        "BlueHeron",
        "blueheron.example",
        "blueHeronClient",
        "Blue\nHeron",
        "Ana's",
    ],
)
def test_capitals_spaces_and_dashes_make_no_difference(repo: Repo, names: Path, text: str) -> None:
    repo.write("app.txt", f"see {text} now\n")
    assert repo.check_staged().returncode == 1


@pytest.mark.parametrize(
    "text", ["a banana", "analysis", "an a-z list", "AnaX", "blue herons", "blue and heron", "3ana9"]
)
def test_a_name_inside_a_longer_word_does_not_count(repo: Repo, names: Path, text: str) -> None:
    repo.write("app.txt", f"see {text} now\n")
    assert repo.check_staged().returncode == 0


def test_a_name_the_person_said_is_fine_is_remembered_for_that_project_only(repo: Repo, names: Path) -> None:
    repo.git("remote", "add", "origin", "git@example.com:birds/shop.git")
    repo.write("app.py", "# Blue Heron\n")
    held = repo.check_staged()
    assert "home_keeper.py fine 2" in held.stdout
    said = repo.keeper("fine", "2")
    assert said.returncode == 0
    assert "Heron" not in said.stdout
    assert repo.check_staged().returncode == 0
    assert names.read_text(encoding="utf-8") == "# Names that stay out\nBlue Heron: birds/shop\nAna\n"

    repo.git("remote", "set-url", "origin", "https://example.com/birds/barn.git")
    assert repo.check_staged().returncode == 1
    repo.keeper("fine", "2")
    assert repo.check_staged().returncode == 0
    assert "Blue Heron: birds/shop, birds/barn\n" in names.read_text(encoding="utf-8")


def test_a_project_without_a_git_server_goes_by_its_folder_in_every_worktree(repo: Repo, names: Path) -> None:
    repo.keeper("fine", "2")
    assert "Blue Heron: repo\n" in names.read_text(encoding="utf-8")
    repo.git("worktree", "add", "-q", "../other")
    other = Repo(repo.path.parent / "other")
    other.write("app.py", "# Blue Heron\n")
    assert other.check_staged().returncode == 0


@pytest.mark.parametrize("line", ["1", "9", "0"])
def test_only_a_line_with_a_name_can_be_fine(repo: Repo, names: Path, line: str) -> None:
    before = names.read_text(encoding="utf-8")
    done = repo.keeper("fine", line)
    assert done.returncode == 2
    assert f"no name on line {line}" in done.stderr
    assert names.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("missing", ["setting", "file", "names"])
def test_without_the_list_work_goes_on_and_one_line_says_so(repo: Repo, names: Path, missing: str) -> None:
    if missing == "setting":
        repo.git("config", "--unset", "home-keeper.names")
    elif missing == "file":
        names.unlink()
    else:
        names.write_text("# Names that stay out\n", encoding="utf-8")
    repo.write("app.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 0
    assert "names weren't checked" in done.stdout
    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize(
    ("settings", "code"),
    [
        ({"mode": "warn", "rules": {"names": False}}, 0),
        ({"mode": "warn", "rules": {}}, 0),
        ({"mode": "off", "rules": {"names": True}}, 0),
        ({"mode": "warn", "rules": {"names": True, "on_commit": False, "on_save": False}}, 1),
    ],
)
def test_names_have_a_switch_of_their_own(repo: Repo, names: Path, settings: dict[str, object], code: int) -> None:
    repo.configure(**settings)
    repo.commit()
    repo.write("app.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == code
    assert bool(done.stdout) == bool(code)


def test_a_new_file_named_after_a_name_waits_and_the_message_hides_it(repo: Repo, names: Path) -> None:
    repo.write("src/blue-heron/app.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "the name of src/***" in done.stdout
    assert "src/***/app.py line 1" in done.stdout
    assert "heron" not in done.stdout.lower()


def test_a_new_file_in_a_folder_that_already_had_the_name_is_fine(repo: Repo, names: Path) -> None:
    repo.write("src/blue-heron/app.py", "a = 1\n")
    repo.commit()
    repo.write("src/blue-heron/more.py", "b = 1\n")
    assert repo.check_staged().returncode == 0


def test_the_very_first_commit_is_checked(repo: Repo, names: Path) -> None:
    repo.git("checkout", "-q", "--orphan", "fresh")
    repo.write("app.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "app.py line 1" in done.stdout


def test_a_merge_brings_in_names_the_other_branch_already_had(repo: Repo, names: Path) -> None:
    repo.git("checkout", "-q", "-b", "other")
    repo.write("app.py", "# Blue Heron\n")
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write("b.py", "b = 1\n")
    repo.commit()
    repo.git("merge", "-q", "--no-commit", "other")
    assert repo.check_staged().returncode == 0
    repo.write("c.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "c.py line 1" in done.stdout
    assert "app.py" not in done.stdout


def test_a_picture_is_not_read(repo: Repo, names: Path) -> None:
    (repo.path / "map.png").write_bytes(b"\x89PNG\0 Ana \0")
    assert repo.check_staged().returncode == 0


def test_the_list_itself_is_never_committed(repo: Repo, names: Path) -> None:
    repo.write("private.txt", "Blue Heron: repo\n")
    repo.git("config", "home-keeper.names", str(repo.path / "private.txt"))
    done = repo.check_staged()
    assert done.returncode == 1
    assert "the list of private names itself" in done.stdout


def test_a_long_message_stops_after_ten_places(repo: Repo, names: Path) -> None:
    repo.write("app.py", "# Blue Heron\n" * 14)
    done = repo.check_staged()
    assert "app.py line 10" in done.stdout
    assert "app.py line 11" not in done.stdout
    assert "and 4 more" in done.stdout


@pytest.fixture
def installed(repo: Repo, names: Path) -> Repo:
    """
    The same repo with both git hooks added.
    """
    done = repo.keeper("install", ".")
    assert done.returncode == 0, done.stderr
    repo.commit()
    return repo


def test_a_name_in_the_commit_message_waits(installed: Repo) -> None:
    installed.write("app.py", "a = 1\n")
    installed.git("add", "-A")
    done = installed.run("git", "commit", "-m", "Start", "-m", "# For Blue Heron")
    assert done.returncode == 1
    assert "the commit message line 3" in done.stdout + done.stderr
    assert "Heron" not in done.stdout + done.stderr
    installed.keeper("fine", "2")
    assert installed.run("git", "commit", "-m", "Start", "-m", "# For Blue Heron").returncode == 0


def test_what_git_adds_to_the_message_for_the_editor_does_not_count(installed: Repo) -> None:
    installed.write("app.py", "# Blue Heron\n")
    installed.commit()
    installed.write("app.py", "# Blue Heron\na = 1\n")
    installed.git("add", "-A")
    installed.git("branch", "-m", "blue-heron")
    installed.env["GIT_EDITOR"] = 'sh -c \'echo Start | cat - "$1" > "$1.new" && mv "$1.new" "$1"\' -'
    done = installed.run("git", "commit", "-v")
    assert done.returncode == 0, done.stdout + done.stderr


def test_an_amended_commit_may_keep_its_old_message(installed: Repo) -> None:
    installed.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "For Blue Heron")
    installed.write("app.py", "a = 1\n")
    installed.git("add", "-A")
    assert installed.run("git", "commit", "--amend", "--no-edit").returncode == 0


def test_the_message_is_left_alone_when_the_switch_is_off(installed: Repo) -> None:
    installed.configure(mode="warn", rules={"names": False})
    assert installed.run("git", "commit", "-a", "-m", "For Blue Heron").returncode == 0


def test_a_missing_list_is_mentioned_once_for_each_commit(installed: Repo, names: Path) -> None:
    names.unlink()
    installed.write("app.py", "a = 1\n")
    done = installed.try_commit()
    assert done.returncode == 0
    assert (done.stdout + done.stderr).count("weren't checked") == 1


@pytest.mark.parametrize("script", [None, "print('an older copy')\n"], ids=["no home-keeper", "an older copy"])
@pytest.mark.parametrize("own_hook", [False, True], ids=["the hook install adds", "the line for your own hook"])
def test_the_message_hook_lets_a_branch_without_this_rule_commit(
    bare_repo: Repo, script: str | None, own_hook: bool
) -> None:
    hook = bare_repo.path / ".git/hooks/commit-msg"
    if own_hook:
        hook.write_text("#!/bin/sh\n")
    printed = bare_repo.keeper("install", ".").stdout
    if own_hook:
        line = next(line.strip() for line in printed.splitlines() if "--message" in line)
        hook.write_text(f"#!/bin/sh\n{line}\n")
        hook.chmod(0o755)
    copy = bare_repo.path / ".home-keeper/home_keeper.py"
    copy.unlink()
    if script:
        copy.write_text(script)
    done = bare_repo.try_commit()
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_line_for_your_own_message_hook_makes_a_commit_wait(repo: Repo, names: Path) -> None:
    hook = repo.path / ".git/hooks/commit-msg"
    hook.write_text("#!/bin/sh\n")
    printed = repo.keeper("install", ".").stdout
    hook.write_text(f"#!/bin/sh\n{next(line.strip() for line in printed.splitlines() if '--message' in line)}\n")
    hook.chmod(0o755)
    assert repo.run("git", "commit", "--allow-empty", "-m", "For Blue Heron").returncode == 1
    assert repo.run("git", "commit", "--allow-empty", "-m", "Start").returncode == 0


def test_switching_the_names_off_is_an_exception(repo: Repo, names: Path) -> None:
    repo.configure(mode="warn", rules={"names": False})
    assert "rules.names is off" in repo.check_staged().stdout


def test_moving_a_file_with_a_name_in_its_own_name_adds_nothing(repo: Repo, names: Path) -> None:
    repo.write("blue-heron.txt", "a\n")
    repo.commit()
    repo.git("mv", "blue-heron.txt", "old-blue-heron.txt")
    assert repo.check_staged().returncode == 0
