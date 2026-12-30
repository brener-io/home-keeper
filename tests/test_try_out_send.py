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


def start(repo: Repo) -> None:
    done = repo.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")


def restart(repo: Repo) -> None:
    """
    With a starting point at what the project has now.
    """
    assert repo.keeper("try-out", "remove", "--apply").returncode == 0
    start(repo)


def read(repo: Repo, *args: str) -> str:
    done = repo.run("git", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def list_branches(repo: Repo) -> list[str]:
    return read(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()


def name_start(repo: Repo) -> str:
    return next(name for name in list_branches(repo) if name.startswith("before-home-keeper-"))


def find_folder(repo: Repo) -> Path:
    listed = read(repo, "worktree", "list", "--porcelain")
    return Path(re.findall(r"^worktree (.+)$", listed, re.MULTILINE)[-1])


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


def test_a_password_in_the_address_is_not_shown(project: Repo) -> None:
    project.git("remote", "set-url", "origin", "https://somebody:hush@git.example.com/shop.git")
    assert "server: origin (https://git.example.com/shop.git)" in send(project).stdout


def test_every_address_that_it_goes_to_is_named(project: Repo, server: Repo) -> None:
    second = add_server(project, "second")
    for place in (server, second):
        project.git("remote", "set-url", "--add", "--push", "origin", str(place.path))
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


def test_the_own_hook_of_the_project_runs_and_can_refuse(project: Repo, server: Repo) -> None:
    hook = project.path / ".git/hooks/pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho 'No: the tests of Blue Heron fail' >&2\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    done = send(project, "--apply")
    assert done.returncode == 1
    assert "wasn't sent" in done.stdout
    assert "No: the tests of *** fail" in done.stdout
    assert done.stdout.endswith("The try-out goes on with the starting point on this computer.\n")
    assert list_branches(server) == ["main"]
    assert "sent to the Git server" not in project.keeper("try-out").stdout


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
