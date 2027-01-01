"""
The starting point of a try-out on the Git server, which is a folder on this computer here.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from programs import NEEDS_PS, is_running
from with_try_outs import find_folder, list_branches, read


@pytest.fixture
def server(bare_repo: Repo) -> Repo:
    """
    A server that has the first commit of the project. Two more were never sent.
    """
    server = add_server(bare_repo, "origin")
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.commit()
    bare_repo.git("push", "-q", "-u", "origin", "main")
    for text in ("one", "two"):
        bare_repo.write("docs/plan.md", f"{text}\n")
        bare_repo.commit()
    return server


@pytest.fixture
def project(bare_repo: Repo, server: Repo) -> Repo:
    """
    The project of that server, on a computer with a list of made-up private names, and with a try-out.
    """
    give_names(bare_repo)
    start(bare_repo)
    return bare_repo


def give_names(repo: Repo) -> None:
    names = repo.path.parent / "names.txt"
    names.write_text("# Names that stay out\nBlue Heron\nAna\n", encoding="utf-8")
    repo.git("config", "home-keeper.names", str(names))


def add_server(repo: Repo, name: str) -> Repo:
    place = repo.path.parent / f"{name}.git"
    repo.git("init", "-q", "--bare", "-b", "main", str(place))
    repo.git("remote", "add", name, str(place))
    return repo.at(place)


def push_to(repo: Repo, *places: Path) -> None:
    """
    Every push of the project goes to these, whichever place it fetches from.
    """
    for place in places:
        repo.git("remote", "set-url", "--add", "--push", "origin", str(place))


def start(repo: Repo) -> None:
    done = repo.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")


def restart(repo: Repo) -> None:
    """
    With a starting point at what the project has now.
    """
    assert repo.keeper("try-out", "remove", "--apply").returncode == 0
    start(repo)


def name_start(repo: Repo) -> str:
    return next(name for name in list_branches(repo) if name.startswith("before-home-keeper-"))


def send(repo: Repo, *more: str) -> subprocess.CompletedProcess[str]:
    done = repo.keeper("try-out", "send", *more)
    assert done.stderr == ""
    return done


# The question


def test_the_question_says_where_it_goes_how_much_who_can_read_it_and_what_it_can_start(
    project: Repo, server: Repo
) -> None:
    done = send(project)
    assert done.returncode == 0
    assert f"server: origin ({server.path})" in done.stdout
    assert "commits that aren't there yet: 2" in done.stdout
    assert "can read" in done.stdout
    assert "automatic builds" in done.stdout
    assert "isn't committed" in done.stdout
    assert "try-out send --apply" in done.stdout
    assert list_branches(server) == ["main"]


def test_the_question_names_the_commits_that_go_along_and_nobody_has_seen(project: Repo) -> None:
    """
    The newest first, each by its first line. A private name in one is hidden, as in every other message.
    """
    for message in ("Write down the opening hours", "Call Blue Heron back\n\nBefore Friday."):
        project.git("commit", "-q", "--allow-empty", "-m", message)
    restart(project)
    said = send(project).stdout
    newest = project.run("git", "rev-parse", "--short", "HEAD").stdout.strip()
    _, _, after = said.partition("commits that aren't there yet: 4, as far as this computer knows\n")
    lines = after.splitlines()
    assert lines[0] == f"    - {newest} Call *** back"
    assert lines[1].endswith(" Write down the opening hours")
    assert [line.startswith("    - ") for line in lines[:5]] == [True, True, True, True, False]
    assert "Blue Heron" not in said
    assert "Before Friday" not in said


def test_of_many_commits_the_question_names_the_newest_and_how_to_see_the_rest(project: Repo) -> None:
    for number in range(20):
        project.git("commit", "-q", "--allow-empty", "-m", f"Step {number}")
    restart(project)
    said = send(project).stdout
    assert "commits that aren't there yet: 22," in said
    assert " Step 19\n" in said
    assert " Step 10\n" in said
    assert " Step 9\n" not in said
    (command,) = re.findall(r"- and 12 more\. To see all of them: (git log .*)", said)
    assert len(project.run(*command.split()).stdout.splitlines()) == 22


def test_when_every_commit_is_there_already_none_is_named(project: Repo) -> None:
    project.git("push", "-q")
    said = send(project).stdout
    assert "commits that aren't there yet: 0," in said
    assert "    - " not in said


def test_a_project_without_a_git_server_gets_no_question(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.commit()
    start(bare_repo)
    done = send(bare_repo)
    assert done.returncode == 0
    assert done.stdout.startswith("This project has no Git server, so there is nothing to ask.")
    assert "the starting point on this computer" in done.stdout
    assert "yes" not in done.stdout


def test_without_a_try_out_there_is_nothing_to_send(bare_repo: Repo, server: Repo) -> None:
    done = send(bare_repo)
    assert done.returncode == 0
    assert done.stdout.startswith("There is no try-out here.")


@pytest.mark.parametrize(
    ("address", "shown"),
    [
        ("http://wilma:hush@localhost:1/shop.git", "http://localhost:1/shop.git"),
        ("http://wilma@flint.example:hush@localhost:1/shop.git", "http://localhost:1/shop.git"),
        ("http://wilma@flint.example:hu@sh@localhost:1/@team/shop.git", "http://localhost:1/@team/shop.git"),
        ("http://wilma@flint.example:hu sh@localhost:1/shop.git", "http://localhost:1/shop.git"),
        ("http://wilma@flint.example:hu/sh@localhost:1/shop.git", "http://localhost:1/shop.git"),
        ("http://localhost:1/@flint/shop.git", "http://localhost:1/@flint/shop.git"),
        ("wilma@flint.example@localhost:shop@2.git", "localhost:shop@2.git"),
        ("gone/wilma@flint:hush.git", "gone/wilma@flint:hush.git"),
    ],
)
def test_no_part_of_a_login_in_the_address_is_shown(project: Repo, address: str, shown: str) -> None:
    project.git("remote", "set-url", "origin", address)
    project.git("config", "core.sshCommand", "echo 'wilma@flint.example@localhost: Permission denied' >&2; exit 1 #")
    asked = send(project)
    assert f"server: origin ({shown})\n" in asked.stdout
    failed = send(project, "--apply")
    assert "Git says:" in failed.stdout
    for done in (asked, failed):
        rest = done.stdout.replace(shown, "")
        assert not re.search("wilma|flint|hu.?sh|sh@", rest), rest


@pytest.mark.parametrize(
    ("address", "shown"),
    [
        ("http://wilma:5150/4711@localhost:1/shop.git", "http://wilma:***@localhost:1/shop.git"),
        ("http://wilma:5150/47@11@gitbox/team/shop.git", "http://wilma:***@gitbox/team/shop.git"),
        ("http://wilma@flint.example:5150/47@localhost:1/shop.git", "http://flint.example:***@localhost:1/shop.git"),
        ("http://localhost:1/team/shop@2.git", "http://localhost:1/team/shop@2.git"),
        ("http://localhost:1/@team/shop.git", "http://localhost:1/@team/shop.git"),
    ],
)
def test_a_password_of_digits_with_a_slash_in_it_is_hidden(project: Repo, address: str, shown: str) -> None:
    """
    It looks like a port with a path behind it.
    """
    project.git("remote", "set-url", "origin", address)
    asked = send(project)
    assert f"server: origin ({shown})\n" in asked.stdout
    failed = send(project, "--apply")
    assert "Git says:" in failed.stdout
    for done in (asked, failed):
        assert not re.search("5150|/47|4711", done.stdout), done.stdout


def test_every_address_that_it_goes_to_is_named(project: Repo, server: Repo) -> None:
    second = add_server(project, "second")
    push_to(project, server.path, second.path)
    assert f"server: origin ({server.path} and {second.path})" in send(project).stdout


# Which server


@pytest.mark.parametrize(
    "settings",
    [["branch.main.pushRemote=copy"], ["remote.pushDefault=copy"], ["branch.main.remote=copy"]],
    ids=["for the pushes of this branch", "for every push", "for this branch"],
)
def test_with_several_servers_it_goes_where_git_pushes_the_branch(
    project: Repo, server: Repo, settings: list[str]
) -> None:
    other = add_server(project, "copy")
    for name, value in (setting.split("=") for setting in settings):
        project.git("config", name, value)
    assert send(project, "--apply").returncode == 0
    assert list_branches(other) == [name_start(project)]
    assert list_branches(server) == ["main"]


def test_without_an_open_branch_it_goes_where_every_push_goes(project: Repo, server: Repo) -> None:
    other = add_server(project, "copy")
    project.git("config", "remote.pushDefault", "copy")
    project.git("checkout", "-q", "--detach")
    assert send(project, "--apply").returncode == 0
    assert (list_branches(other), list_branches(server)) == ([name_start(project)], ["main"])


def test_when_no_server_is_the_one_of_this_branch_nothing_is_asked(project: Repo, server: Repo) -> None:
    add_server(project, "copy")
    project.git("config", "branch.main.pushRemote", "https://git.example.com/fork.git")
    done = send(project, "--apply")
    assert done.returncode == 0
    assert "None of this project's Git servers (copy, origin)" in done.stdout
    assert list_branches(server) == ["main"]


# Private names


def test_it_finds_a_name_that_a_later_commit_took_out_again(project: Repo, server: Repo) -> None:
    project.write("docs/plan.md", "one\ntwo for Blue Heron\n")
    project.commit()
    commit = read(project, "rev-parse", "HEAD")
    project.write("docs/plan.md", "one\n")
    project.commit()
    restart(project)
    for done, code in ((send(project), 0), (send(project, "--apply"), 1)):
        assert done.returncode == code
        assert f"the name on line 2 of the list: docs/plan.md (commit {commit[:10]}) line 2" in done.stdout
        assert "Blue Heron" not in done.stdout
        assert "the person's yes to this" not in done.stdout
    assert list_branches(server) == ["main"]


def test_it_finds_a_name_in_a_message(project: Repo, server: Repo) -> None:
    project.git("commit", "-q", "--allow-empty", "-m", "Plan\n\nAsked for by Ana")
    commit = read(project, "rev-parse", "HEAD")
    restart(project)
    done = send(project, "--apply")
    assert done.returncode == 1
    assert f"the name on line 3 of the list: the message of commit {commit[:10]} line 3" in done.stdout
    assert list_branches(server) == ["main"]


def test_it_finds_a_name_in_the_path_of_a_file(project: Repo) -> None:
    project.write("docs/blue-heron.md", "x\n")
    project.commit()
    restart(project)
    done = send(project)
    assert "the name on line 2 of the list: the name of docs/***.md (commit " in done.stdout


def merge_with_a_name(project: Repo, there: str) -> None:
    """
    A merge of a branch that the server has, so that only the merge itself is new.
    """
    project.git("push", "-q", "origin", "main")
    project.git("checkout", "-q", "-b", "side", "HEAD~1")
    project.write("docs/side.md", there)
    project.commit()
    project.git("push", "-q", "origin", "side")
    project.git("checkout", "-q", "main")
    project.git("merge", "-q", "--no-ff", "--no-commit", "side")


def test_it_finds_a_name_that_only_a_merge_adds(project: Repo) -> None:
    merge_with_a_name(project, "side\n")
    project.write("docs/side.md", "side of Blue Heron\n")
    project.commit()
    restart(project)
    done = send(project)
    assert "commits that aren't there yet: 1," in done.stdout
    assert "the name on line 2 of the list: docs/side.md (commit " in done.stdout


def test_a_name_that_a_merge_takes_from_the_server_is_not_new(project: Repo) -> None:
    merge_with_a_name(project, "side of Blue Heron\n")
    project.commit()
    restart(project)
    done = send(project)
    assert "No private name is in those commits" in done.stdout


def test_a_name_that_was_there_before_is_not_new(bare_repo: Repo) -> None:
    server = add_server(bare_repo, "origin")
    bare_repo.write("docs/plan.md", "for Blue Heron\n")
    bare_repo.commit()
    bare_repo.git("push", "-q", "origin", "main")
    bare_repo.write("docs/plan.md", "for Blue Heron\nand more\n")
    bare_repo.commit()
    give_names(bare_repo)
    start(bare_repo)
    assert send(bare_repo, "--apply").returncode == 0
    assert name_start(bare_repo) in list_branches(server)


def test_it_goes_after_the_person_said_in_their_own_terminal_that_the_name_is_fine(project: Repo, server: Repo) -> None:
    project.write("docs/plan.md", "for Blue Heron\n")
    project.commit()
    restart(project)
    done = send(project)
    typed = re.search(r"^    cd .+ fine 2$", done.stdout, re.MULTILINE)
    assert typed, done.stdout
    assert str(SCRIPT.parent) in typed[0] or str(find_folder(project)) in typed[0]
    assert project.keeper("fine", "2", env={"CLAUDECODE": "1"}).returncode != 0
    assert send(project, "--apply").returncode == 1
    assert project.apart("fine", "2").returncode == 0
    assert send(project, "--apply").returncode == 0
    assert name_start(project) in list_branches(server)


def test_without_a_list_the_person_is_asked_for_the_names_first(project: Repo, server: Repo) -> None:
    project.git("config", "--unset", "home-keeper.names")
    for done, code in ((send(project), 0), (send(project, "--apply"), 1)):
        assert done.returncode == code
        assert "ask the person first which names must stay out of this project" in done.stdout
        assert "the person's yes to this" not in done.stdout
    assert list_branches(server) == ["main"]
    assert "try-out send --apply --without-names" in send(project, "--without-names").stdout
    assert send(project, "--apply", "--without-names").returncode == 0
    assert name_start(project) in list_branches(server)


def test_a_word_that_there_are_no_names_does_not_switch_the_list_off(project: Repo, server: Repo) -> None:
    project.write("docs/plan.md", "for Blue Heron\n")
    project.commit()
    restart(project)
    assert send(project, "--apply", "--without-names").returncode == 1
    assert list_branches(server) == ["main"]


# Sending


def test_after_the_yes_the_starting_point_is_there_as_it_is_here(project: Repo, server: Repo) -> None:
    project.git("tag", "-a", "v1", "-m", "v1")
    project.git("config", "push.followTags", "true")
    done = send(project, "--apply")
    begun = name_start(project)
    assert done.returncode == 0
    assert f"The starting point is on origin ({server.path}) now, as {begun}." in done.stdout
    assert read(server, "rev-parse", begun) == read(project, "rev-parse", begun)
    assert sorted(list_branches(server)) == sorted([begun, "main"])
    assert read(server, "tag") == ""
    assert "sent to the Git server origin too" in project.keeper("try-out").stdout


def test_once_it_is_there_nothing_is_asked_again(project: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    assert "already" in send(project).stdout
    assert send(project, "--apply").returncode == 0


def test_when_only_a_part_has_it_each_place_is_named_with_what_is_there(project: Repo, server: Repo) -> None:
    second, third = add_server(project, "second"), add_server(project, "third")
    push_to(project, server.path, second.path, third.path)
    away = third.path.rename(third.path.with_name("away.git"))
    refuses = second.path / "hooks/pre-receive"
    refuses.parent.mkdir(exist_ok=True)
    refuses.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    refuses.chmod(0o755)
    for more in (["--apply"], [], ["--apply"]):
        done = send(project, *more)
        assert done.returncode == len(more)
        assert f"  - it is there: {server.path}\n" in done.stdout
        assert f"  - it isn't there: {second.path}\n" in done.stdout
        assert f"  - not known, because it can't be asked now: {third.path}\n" in done.stdout
        assert "wasn't sent" not in done.stdout
        assert "try-out send --apply\n" in done.stdout
    refuses.unlink()
    away.rename(third.path)
    assert send(project, "--apply").returncode == 0
    assert list_branches(second) == list_branches(third) == [name_start(project)]
    said = send(project).stdout
    assert "already" in said
    assert "--apply" not in said


def add_push_hook(repo: Repo, *lines: str) -> None:
    hook = repo.path / ".git/hooks/pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("\n".join(("#!/bin/sh", *lines, "exit 1\n")), encoding="utf-8")
    hook.chmod(0o755)


@pytest.mark.parametrize("where", ["", " >&2"], ids=["on standard output", "on standard error"])
def test_the_own_hook_of_the_project_runs_and_can_refuse(project: Repo, server: Repo, where: str) -> None:
    add_push_hook(project, f"echo 'No: the tests of Blue Heron fail'{where}")
    done = send(project, "--apply")
    assert done.returncode == 1
    assert "wasn't sent" in done.stdout
    assert "No: the tests of *** fail" in done.stdout
    assert done.stdout.endswith("The try-out goes on with the starting point on this computer.\n")
    assert list_branches(server) == ["main"]
    assert "sent to the Git server" not in project.keeper("try-out").stdout


def test_a_reason_that_looks_like_the_report_of_git_is_shown_and_not_believed(project: Repo, server: Repo) -> None:
    lines = ("To push, run the tests", "*\\tshop: 3 passed", "!\\tcart: 1 failed")
    add_push_hook(project, *(f"printf '{line}\\n'" for line in lines), "seq 100 >&2")
    done = send(project, "--apply")
    assert done.returncode == 1
    for line in ("To push, run the tests", "*\tshop: 3 passed", "!\tcart: 1 failed"):
        assert done.stdout.count(f"  {line}\n") == 1
    assert "The starting point wasn't sent" in done.stdout
    assert "sent to the Git server" not in project.keeper("try-out").stdout


def test_a_hook_that_refuses_the_delete_is_heard_too(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    add_push_hook(project, "echo 'No: ask Blue Heron first'")
    done = send(project, "--delete", "--apply")
    assert (done.returncode, "No: ask *** first" in done.stdout) == (1, True)
    assert name_start(project) in list_branches(server)


def test_when_the_server_is_gone_the_try_out_goes_on(project: Repo) -> None:
    project.git("remote", "set-url", "origin", str(project.path.parent / "gone.git"))
    done = send(project, "--apply")
    assert done.returncode == 1
    assert "wasn't sent" in done.stdout
    assert "Git says:" in done.stdout
    assert done.stdout.endswith("The try-out goes on with the starting point on this computer.\n")
    assert project.keeper("try-out").returncode == 0


def test_a_branch_of_somebody_else_with_that_name_stays(project: Repo, server: Repo) -> None:
    begun = name_start(project)
    for theirs in ("main~2", "main"):
        project.git("push", "-q", "--force", str(server.path), f"{theirs}:refs/heads/{begun}")
        before = read(server, "rev-parse", begun)
        done = send(project, "--apply")
        assert done.returncode == 1
        assert f"has a branch {begun} already, which stays" in done.stdout
        assert read(server, "rev-parse", begun) == before
        assert "wasn't sent to a Git server from here" in send(project, "--delete", "--apply").stdout
        assert read(server, "rev-parse", begun) == before


@NEEDS_PS
def test_a_login_that_nobody_answers_does_not_hold_the_session(project: Repo) -> None:
    waiting = project.path.parent / "waiting"
    project.git("remote", "set-url", "origin", "ssh://git.invalid/shop.git")
    project.git("config", "core.sshCommand", f"echo $$ > '{waiting}'; exec sleep 600 #")
    done = send(project, "--apply", "--seconds", "3")
    assert done.returncode == 1
    assert "It isn't known whether" in done.stdout
    assert "waited for a login" in done.stdout
    assert "--seconds 18" in done.stdout
    assert done.stdout.endswith("The try-out goes on with the starting point on this computer.\n")
    if waiting.exists() and (number := waiting.read_text(encoding="utf-8").strip()):  # a slow computer never got there
        assert not is_running(number)


# Taking it away again


def test_it_is_deleted_on_the_server_only_after_a_yes_of_its_own(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    begun = name_start(project)
    planned = project.keeper("try-out", "remove").stdout
    assert "This stays: the copy of the starting point on the Git server origin." in planned
    assert "try-out send --delete" in planned
    asked = send(project, "--delete")
    assert (asked.returncode, "Nothing was deleted" in asked.stdout) == (0, True)
    assert begun in list_branches(server)
    done = send(project, "--delete", "--apply")
    assert (done.returncode, f"Deleted {begun} on origin" in done.stdout) == (0, True)
    assert list_branches(server) == ["main"]
    assert name_start(project) == begun
    assert "on the Git server" not in project.keeper("try-out", "remove").stdout


def test_removing_the_try_out_alone_leaves_the_copy_on_the_server_and_says_so(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    begun = name_start(project)
    done = project.keeper("try-out", "remove", "--apply")
    assert done.returncode == 0
    assert f"On the Git server origin there is still the branch {begun}." in done.stdout
    assert begun in list_branches(server)


def test_a_copy_that_outlived_the_try_out_comes_with_the_command_that_deletes_it(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    begun = name_start(project)
    removed = project.keeper("try-out", "remove", "--apply").stdout
    for said in (removed, send(project, "--delete").stdout, send(project, "--delete", "--apply").stdout):
        assert f"  git push --delete origin {begun}\n" in said
        assert "for everybody who uses that server" in said
    assert begun in list_branches(server)
    project.git("push", "-q", "--delete", "origin", begun)
    said = send(project, "--delete").stdout
    assert said.startswith("There is no try-out here.")
    assert "git push" not in said


def test_after_sending_deleting_and_removing_the_project_is_as_it_was(bare_repo: Repo, server: Repo) -> None:
    give_names(bare_repo)
    before = (bare_repo.path / ".git/config").read_bytes(), read(bare_repo, "for-each-ref")
    start(bare_repo)
    assert send(bare_repo, "--apply").returncode == 0
    assert send(bare_repo, "--delete", "--apply").returncode == 0
    assert bare_repo.keeper("try-out", "remove", "--apply").returncode == 0
    assert ((bare_repo.path / ".git/config").read_bytes(), read(bare_repo, "for-each-ref")) == before
    assert list_branches(server) == ["main"]


def test_a_copy_that_somebody_added_to_is_not_deleted(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    begun = name_start(project)
    project.git("commit", "-q", "--allow-empty", "-m", "theirs")
    project.git("push", "-q", str(server.path), f"HEAD:refs/heads/{begun}")
    done = send(project, "--delete", "--apply")
    assert (done.returncode, "Somebody can have work in it" in done.stdout) == (1, True)
    assert begun in list_branches(server)


def test_a_copy_that_somebody_deleted_is_no_problem(project: Repo, server: Repo) -> None:
    assert send(project, "--apply").returncode == 0
    server.git("branch", "-D", name_start(project))
    done = send(project, "--delete", "--apply")
    assert (done.returncode, "nothing to delete" in done.stdout) == (0, True)
    assert "sent to the Git server" not in project.keeper("try-out").stdout


@pytest.mark.parametrize("others", [0, 1], ids=["the only one", "the second of two"])
def test_a_copy_stays_known_while_a_place_that_it_was_sent_to_is_away(project: Repo, server: Repo, others: int) -> None:
    second = add_server(project, "second")
    push_to(project, *[server.path][:others], second.path)
    assert send(project, "--apply").returncode == 0
    begun = name_start(project)
    away = second.path.rename(second.path.with_name("away.git"))
    for _ in range(2):  # the second time, the first place has no such branch any more
        done = send(project, "--delete", "--apply")
        assert done.returncode == 1
        assert f"{second.path} can't be asked now" in done.stdout
        assert "Git says:" in done.stdout
        assert "nothing to delete" not in done.stdout
        assert "Somebody can have work in it" not in done.stdout
        assert "sent to the Git server origin too" in project.keeper("try-out").stdout
    away.rename(second.path)
    done = send(project, "--delete", "--apply")
    assert (done.returncode, f"Deleted {begun} on origin" in done.stdout) == (0, True)
    assert (list_branches(server), list_branches(second)) == (["main"], [])
    assert "sent to the Git server" not in project.keeper("try-out").stdout


def test_a_place_that_refuses_the_delete_is_not_taken_for_somebody_elses_work(project: Repo, server: Repo) -> None:
    second = add_server(project, "second")
    push_to(project, server.path, second.path)
    assert send(project, "--apply").returncode == 0
    second.git("config", "receive.denyDeletes", "true")
    for _ in range(2):  # the second time, the first place has no such branch any more
        done = send(project, "--delete", "--apply")
        assert (done.returncode, "deletion prohibited" in done.stdout) == (1, True)
        assert "Somebody can have work in it" not in done.stdout
    assert (list_branches(server), list_branches(second)) == (["main"], [name_start(project)])
    assert "sent to the Git server origin too" in project.keeper("try-out").stdout


def test_a_copy_stays_known_when_git_would_ask_for_it_at_another_place(project: Repo, server: Repo) -> None:
    second = add_server(project, "second")
    push_to(project, Path("shop"))
    project.git("config", f"url.{second.path}.insteadOf", "shop")
    project.git("config", f"url.{server.path}.insteadOf", str(second.path))
    assert send(project, "--apply").returncode == 0
    assert list_branches(second) == [name_start(project)]
    second.git("config", "receive.denyDeletes", "true")
    done = send(project, "--delete", "--apply")
    assert (done.returncode, f"{second.path} can't be asked now" in done.stdout) == (1, True)
    assert "sent to the Git server origin too" in project.keeper("try-out").stdout


# When Git pushes to another place than it fetches from


@pytest.mark.parametrize("others", [0, 1], ids=["the only one", "the second of two"])
def test_a_place_that_nothing_is_fetched_from_gets_every_commit_looked_at(
    project: Repo, server: Repo, others: int
) -> None:
    project.write("docs/plan.md", "for Blue Heron\n")
    project.commit()
    project.git("push", "-q")
    restart(project)
    second = add_server(project, "second")
    assert "commits that aren't there yet: 0," in send(project).stdout
    push_to(project, *[server.path][:others], second.path)
    asked = send(project)
    assert "commits that aren't there yet: 4, which is all of them" in asked.stdout
    for done in (asked, send(project, "--apply")):
        assert "the name on line 2 of the list: docs/plan.md (commit " in done.stdout
        assert "No private name" not in done.stdout
    assert list_branches(second) == []
