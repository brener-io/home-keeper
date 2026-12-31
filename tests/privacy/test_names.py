from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_LINKS, NEEDS_READ_ONLY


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
        ({"app.py": "# Blue Heron\n", "b.py": "b = 1\n"}, {"app.py": "a = 1\n", "b.py": "  # Blue Heron\n"}),
        ({"app.py": "a\nb\n# Blue Heron\nc\n"}, {"app.py": "# Blue Heron\na\nb\nc\nd\n"}),
    ],
    ids=["on a line that was edited", "moved to another file", "moved in the same file"],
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
        "HTTPBlueHeron",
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
    said = repo.apart("fine", "2")
    assert said.returncode == 0
    assert "Heron" not in said.stdout
    assert repo.check_staged().returncode == 0
    assert names.read_text(encoding="utf-8") == "# Names that stay out\nBlue Heron: birds/shop\nAna\n"

    repo.git("remote", "set-url", "origin", "https://example.com/birds/barn.git")
    assert repo.check_staged().returncode == 1
    repo.apart("fine", "2")
    assert repo.check_staged().returncode == 0
    assert "Blue Heron: birds/shop, birds/barn\n" in names.read_text(encoding="utf-8")


def test_a_project_without_a_git_server_goes_by_its_folder_in_every_worktree(repo: Repo, names: Path) -> None:
    repo.apart("fine", "2")
    assert f"Blue Heron: {repo.path.resolve()}\n" in names.read_text(encoding="utf-8")
    repo.git("worktree", "add", "-q", "../other")
    other = Repo(repo.path.parent / "other")
    other.write("app.py", "# Blue Heron\n")
    assert other.check_staged().returncode == 0


def test_fine_is_still_remembered_once_the_project_gets_a_git_server(repo: Repo, names: Path) -> None:
    repo.apart("fine", "2")
    repo.git("remote", "add", "origin", "git@example.com:birds/shop.git")
    repo.write("app.py", "# Blue Heron\n")
    assert repo.check_staged().returncode == 0


def test_fine_does_not_count_for_another_folder_with_the_same_name(repo: Repo, names: Path) -> None:
    names.write_text(f"Blue Heron: /elsewhere/{repo.path.name}\n", encoding="utf-8")
    repo.write("app.py", "# Blue Heron\n")
    assert repo.check_staged().returncode == 1


@pytest.mark.parametrize("line", ["1", "9", "0"])
def test_only_a_line_with_a_name_can_be_fine(repo: Repo, names: Path, line: str) -> None:
    before = names.read_text(encoding="utf-8")
    done = repo.apart("fine", line)
    assert done.returncode == 2
    assert f"no name on line {line}" in done.stderr
    assert names.read_text(encoding="utf-8") == before


def not_checked(repo: Repo) -> str:
    """
    What the check says when it lets a private name through, in one line.
    """
    repo.write("app.py", "# Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 0
    assert "names weren't checked" in done.stdout
    assert len(done.stdout.splitlines()) == 1
    return done.stdout


def test_without_a_list_work_goes_on_and_one_line_says_so(repo: Repo, names: Path) -> None:
    repo.git("config", "--unset", "home-keeper.names")
    assert "no list is set on this computer" in not_checked(repo)


def test_a_list_that_is_gone_is_said_to_be_gone(repo: Repo, names: Path) -> None:
    names.unlink()
    assert "isn't in its place" in not_checked(repo)


def test_a_list_without_names_is_said_to_be_empty(repo: Repo, names: Path) -> None:
    names.write_text("# Names that stay out\n", encoding="utf-8")
    assert "has no names in it" in not_checked(repo)


def test_a_list_that_is_not_utf_8_is_said_to_be_unreadable(repo: Repo, names: Path) -> None:
    names.write_bytes("Zoë\nBlue Heron\n".encode("latin-1"))
    assert "can't be read as UTF-8 text" in not_checked(repo)
    assert "can't be read as UTF-8 text" in repo.apart("fine", "2").stderr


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
    installed.apart("fine", "2")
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


def leave_an_older_script(repo: Repo, script: str | None) -> None:
    copy = repo.path / ".home-keeper/home_keeper.py"
    copy.unlink()
    if script:
        copy.write_text(script, encoding="utf-8")


@pytest.fixture
def own_hook(repo: Repo, names: Path) -> Repo:
    """
    A repo with a commit-msg hook of its own, which got the line that install prints.
    """
    repo.write(".git/hooks/commit-msg", "#!/bin/sh\n")
    printed = repo.keeper("install", ".").stdout
    line = next(line.strip() for line in printed.splitlines() if "--message" in line)
    repo.write(".git/hooks/commit-msg", f"#!/bin/sh\n{line}\n")
    (repo.path / ".git/hooks/commit-msg").chmod(0o755)
    return repo


OLDER = pytest.mark.parametrize("script", [None, "print('an older copy')\n"], ids=["no home-keeper", "an older copy"])


@OLDER
def test_the_message_hook_lets_a_branch_without_this_rule_commit(bare_repo: Repo, script: str | None) -> None:
    bare_repo.keeper("install", ".")
    leave_an_older_script(bare_repo, script)
    done = bare_repo.try_commit()
    assert done.returncode == 0, done.stdout + done.stderr


@OLDER
def test_the_line_for_your_own_hook_lets_a_branch_without_this_rule_commit(own_hook: Repo, script: str | None) -> None:
    leave_an_older_script(own_hook, script)
    own_hook.write("app.py", "a = 1\n")
    done = own_hook.try_commit()
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_line_for_your_own_message_hook_makes_a_commit_wait(own_hook: Repo) -> None:
    assert own_hook.run("git", "commit", "--allow-empty", "-m", "For Blue Heron").returncode == 1
    assert own_hook.run("git", "commit", "--allow-empty", "-m", "Start").returncode == 0


def test_switching_the_names_off_is_an_exception(repo: Repo, names: Path) -> None:
    repo.configure(mode="warn", rules={"names": False})
    assert "rules.names is off" in repo.check_staged().stdout


def test_moving_a_file_with_a_name_in_its_own_name_adds_nothing(repo: Repo, names: Path) -> None:
    repo.write("blue-heron.txt", "a\n")
    repo.commit()
    repo.git("mv", "blue-heron.txt", "old-blue-heron.txt")
    assert repo.check_staged().returncode == 0


def test_new_text_waits_even_when_an_old_mention_goes_in_the_same_commit(repo: Repo, names: Path) -> None:
    repo.write("old.txt", "# Blue Heron\n")
    repo.write("app.py", "# Blue Heron, one\na = 1\nb = 2\n")
    repo.commit()
    repo.git("rm", "-q", "old.txt")
    repo.write("app.py", "a = 1\nb = 2\n# A deal with Blue Heron\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "app.py line 3" in done.stdout


def test_a_file_that_is_renamed_and_edited_keeps_its_old_mentions(repo: Repo, names: Path) -> None:
    lines = [f"line {number}\n" for number in range(20)]
    repo.write("src/app.py", "".join(["# Blue Heron, one\n", *lines]))
    repo.commit()
    repo.git("mv", "src/app.py", "main.py")
    repo.write("main.py", "".join(["# Blue Heron, two\n", *lines]))
    assert repo.check_staged().returncode == 0


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("blue-heron/app.py", "old-blue-heron/app.py"),
        ("docs/blue-heron.txt", "docs/blue-heron/index.txt"),
        ("blue-heron/app.py", "clients/blue-heron/src/app.py"),
    ],
)
def test_a_file_or_folder_that_moves_may_keep_the_name_it_had(repo: Repo, names: Path, before: str, after: str) -> None:
    repo.write(before, "a = 1\n")
    repo.commit()
    (repo.path / before).unlink()
    repo.write(after, "a = 1\n")
    done = repo.check_staged()
    assert done.returncode == 0, done.stdout


def test_a_new_file_waits_even_when_another_file_with_the_name_goes(repo: Repo, names: Path) -> None:
    repo.write("blue-heron.txt", "one\n")
    repo.commit()
    repo.git("rm", "-q", "blue-heron.txt")
    repo.write("blue-heron-deal.txt", "something else\n")
    assert repo.check_staged().returncode == 1


def test_a_merge_may_keep_the_same_line_from_both_branches(repo: Repo, names: Path) -> None:
    middle = "".join(f"line {number}\n" for number in range(9))
    repo.write("app.txt", middle)
    repo.commit()
    repo.git("checkout", "-q", "-b", "other")
    repo.write("app.txt", f"{middle}# Blue Heron\n")
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write("app.txt", f"# Blue Heron\n{middle}")
    repo.commit()
    repo.git("merge", "-q", "--no-commit", "other")
    assert (repo.path / "app.txt").read_text(encoding="utf-8") == f"# Blue Heron\n{middle}# Blue Heron\n"
    done = repo.check_staged()
    assert done.returncode == 0, done.stdout


def test_a_list_saved_with_a_mark_at_its_start_still_counts(repo: Repo, names: Path) -> None:
    names.write_text("Blue Heron\n", encoding="utf-8-sig")
    repo.write("app.py", "# Blue Heron\n")
    assert "fine 1" in repo.check_staged().stdout


@pytest.mark.parametrize("attribute", ["-diff", "binary"])
def test_a_text_file_that_git_shows_no_changes_for_is_read_too(repo: Repo, names: Path, attribute: str) -> None:
    repo.write(".gitattributes", f"*.lock {attribute}\n")
    repo.write("a.lock", "one\nBlue Heron\n")
    assert "a.lock line 2" in repo.check_staged().stdout


def test_a_new_file_that_is_not_part_of_the_commit_does_not_count(repo: Repo, names: Path) -> None:
    (repo.path / "blue-heron.txt").write_text("a\n", encoding="utf-8")
    repo.git("add", "-N", "blue-heron.txt")
    done = repo.keeper("check", "--staged")
    assert done.returncode == 0, done.stdout


def test_other_warnings_hide_the_name_while_the_commit_waits(repo: Repo, names: Path) -> None:
    repo.write("docs/blue-heron.md", "Something\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "docs/***.md: no other note links to it" in done.stdout
    assert "heron" not in done.stdout.lower()


def test_the_script_can_be_added_whatever_common_word_is_on_the_list(bare_repo: Repo) -> None:
    names = bare_repo.path.parent / "names.txt"
    names.write_text("Ana\nBlue Heron\n", encoding="utf-8")
    bare_repo.git("config", "home-keeper.names", str(names))
    bare_repo.keeper("install", ".")
    bare_repo.configure(mode="warn", rules={"names": True})
    done = bare_repo.try_commit()
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_line_that_git_copies_from_an_older_commit_message_is_not_new(installed: Repo) -> None:
    installed.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "For Blue Heron")
    assert installed.run("git", "commit", "--allow-empty", "--fixup", "HEAD").returncode == 0
    assert installed.run("git", "commit", "--allow-empty", "-m", "Ask Blue Heron").returncode == 1


def test_a_comment_that_git_keeps_in_the_message_counts(installed: Repo) -> None:
    installed.git("config", "commit.cleanup", "whitespace")
    installed.env["GIT_EDITOR"] = 'sh -c \'printf "Start\\n# Blue Heron\\n" > "$1"\' -'
    done = installed.run("git", "commit", "--allow-empty")
    assert done.returncode == 1, done.stdout + done.stderr


@NEEDS_LINKS
def test_a_link_to_the_list_waits(repo: Repo, names: Path) -> None:
    (repo.path / "mine").symlink_to("../names.txt")
    assert "the list of private names itself" in repo.check_staged().stdout


def test_the_place_of_the_list_waits(repo: Repo, names: Path) -> None:
    repo.write("notes.txt", f"My names are in {names}\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "where the list is kept: notes.txt line 1" in done.stdout
    assert str(names) not in done.stdout
    assert "home_keeper.py fine" not in done.stdout


def test_a_place_is_named_once_however_often_the_name_is_on_that_line(repo: Repo, names: Path) -> None:
    repo.write("app.py", "# Blue Heron, Blue Heron, Blue Heron\n")
    assert repo.check_staged().stdout.count("app.py line 1") == 1


@pytest.mark.parametrize(
    ("listed", "written"),
    [
        ("Zoë", "Zoe\u0308"),
        ("Heron's Nest", "Heron\u2019s Nest"),
        ("https://heron.example", "see https://heron.example/a"),
    ],
    ids=["another kind of accent", "another kind of apostrophe", "a web address"],
)
def test_other_ways_to_write_the_same_letters_count(repo: Repo, names: Path, listed: str, written: str) -> None:
    names.write_text(f"{listed}\n", encoding="utf-8")
    repo.write("app.txt", f"{written}\n")
    assert repo.check_staged().returncode == 1


def test_a_web_address_on_the_list_leaves_other_addresses_alone(repo: Repo, names: Path) -> None:
    names.write_text("https://heron.example\n", encoding="utf-8")
    repo.write("app.txt", "https://owl.example\n")
    assert repo.check_staged().returncode == 0
    repo.apart("fine", "1")
    repo.write("app.txt", "https://heron.example\n")
    assert repo.check_staged().returncode == 0


def test_a_long_word_is_not_put_together_from_two_sentences(repo: Repo, names: Path) -> None:
    names.write_text("Seaside\n", encoding="utf-8")
    repo.write("app.txt", "By the sea. Side by side.\n")
    assert repo.check_staged().returncode == 0


def test_a_message_file_that_is_not_there_is_a_mistake_not_a_name(repo: Repo, names: Path) -> None:
    done = repo.keeper("check", "--message", "nothing.txt")
    assert (done.returncode, done.stdout) == (2, "")
    assert "nothing.txt" in done.stderr


@NEEDS_READ_ONLY
def test_a_list_that_can_not_be_written_is_a_mistake_with_a_clear_message(repo: Repo, names: Path) -> None:
    names.chmod(0o444)
    done = repo.apart("fine", "2")
    assert done.returncode == 2
    assert "can't be changed" in done.stderr
    assert "Traceback" not in done.stderr


@pytest.fixture
def conflict(repo: Repo, names: Path) -> Repo:
    """
    Two branches that both changed the only line with a name, halfway through a merge.
    """
    repo.write("app.txt", "Ask Blue Heron\n")
    repo.commit()
    repo.git("checkout", "-q", "-b", "other")
    repo.write("app.txt", "Ask Blue Heron on Monday\n")
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write("app.txt", "Ask Blue Heron on Friday\n")
    repo.commit()
    assert repo.run("git", "merge", "-q", "other").returncode == 1
    return repo


@pytest.mark.parametrize("line", [1, 2])
def test_a_new_sentence_waits_while_a_merge_is_put_right(conflict: Repo, line: int) -> None:
    lines = ["Ask Blue Heron on Friday\n"]
    lines.insert(line - 1, "Blue Heron pays 5 million\n")
    conflict.write("app.txt", "".join(lines))
    done = conflict.check_staged()
    assert done.returncode == 1
    assert f"app.txt line {line}\n" in done.stdout


def test_a_line_made_out_of_both_branches_is_not_new(conflict: Repo) -> None:
    conflict.write("app.txt", "Ask Blue Heron on Monday or Friday\n")
    assert conflict.check_staged().returncode == 0


def test_the_new_line_is_named_and_not_the_old_one_beside_it(repo: Repo, names: Path) -> None:
    repo.write("app.txt", "Ask Blue Heron on Monday\n")
    repo.commit()
    repo.write("app.txt", "Blue Heron pays 5 million\nAsk Blue Heron on Friday\n")
    assert "app.txt line 1\n" in repo.check_staged().stdout


@pytest.mark.parametrize("command", ["cherry-pick", "revert"])
def test_a_message_that_git_takes_from_an_older_commit_is_not_new(installed: Repo, command: str) -> None:
    installed.write("app.txt", "one\n")
    installed.commit()
    installed.git("checkout", "-q", "-b", "other")
    installed.write("app.txt", "two\n")
    installed.git("commit", "-q", "-a", "--no-verify", "-m", "For Blue Heron")
    if command == "cherry-pick":
        installed.git("checkout", "-q", "main")
    installed.write("app.txt", "three\n")
    installed.commit()
    commit = "other" if command == "cherry-pick" else "HEAD~1"
    assert installed.run("git", command, commit).returncode == 1
    installed.write("app.txt", "four\n")
    installed.git("add", "-A")
    installed.env["GIT_EDITOR"] = "true"
    done = installed.run("git", command, "--continue")
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_messages_of_a_branch_that_is_squashed_are_not_new(installed: Repo) -> None:
    installed.git("checkout", "-q", "-b", "other")
    installed.write("app.txt", "two\n")
    installed.git("add", "-A")
    installed.git("commit", "-q", "--no-verify", "-m", "For Blue Heron")
    installed.git("checkout", "-q", "main")
    installed.git("merge", "-q", "--squash", "other")
    installed.env["GIT_EDITOR"] = "true"
    done = installed.run("git", "commit")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize(
    "written", ["{home}/My Files/list.txt", "~/My\\ Files/list.txt", "${{HOME}}/My%20Files/list.txt"]
)
def test_the_place_of_the_list_waits_however_it_is_written(repo: Repo, names: Path, written: str) -> None:
    home = repo.path.parent / "home"
    (home / "My Files").mkdir(parents=True)
    repo.set_home(home)
    names.rename(home / "My Files/list.txt")
    repo.git("config", "home-keeper.names", "~/My Files/list.txt")
    repo.write("notes.txt", f"See {written.format(home=home)}\n")
    done = repo.check_staged()
    assert done.returncode == 1
    assert "where the list is kept: notes.txt line 1" in done.stdout


def test_two_projects_with_the_same_end_to_their_address_stay_apart(repo: Repo, names: Path) -> None:
    repo.git("remote", "add", "origin", "https://t@example.com/one/docs/site.git")
    repo.apart("fine", "2")
    assert "Blue Heron: one/docs/site\n" in names.read_text(encoding="utf-8")
    names.write_text("Blue Heron: two/docs/site\n", encoding="utf-8")
    repo.write("app.py", "# Blue Heron\n")
    assert repo.check_staged().returncode == 1


@NEEDS_LINKS
def test_a_link_that_points_to_itself_is_let_through(repo: Repo, names: Path) -> None:
    (repo.path / "loop").symlink_to("loop")
    done = repo.check_staged()
    assert (done.returncode, done.stderr) == (0, "")


def test_a_file_name_that_is_not_utf_8_can_be_shown(repo: Repo, names: Path) -> None:
    repo.write("app.py", "# Blue Heron\n")
    repo.git("add", "-A")
    line = repo.run("git", "ls-files", "-s", "app.py").stdout.split()
    entry = f"{line[0]} {line[1]}\t".encode() + b"caf\xe9.py\0"
    subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=repo.path, env=repo.env, input=entry, check=True)
    done = repo.keeper("check", "--staged")
    assert done.returncode == 1
    assert "Traceback" not in done.stderr
    assert "app.py line 1" in done.stdout


def test_check_by_hand_says_when_names_are_on_and_there_is_no_list(repo: Repo, names: Path) -> None:
    repo.configure(mode="warn", rules={"names": True})
    assert "names weren't checked" not in repo.apart("check").stdout
    names.unlink()
    done = repo.apart("check")
    assert done.returncode == 0
    assert done.stdout.count("names weren't checked") == 1
    repo.configure(mode="warn", rules={"names": False})
    assert "names weren't checked" not in repo.apart("check").stdout
