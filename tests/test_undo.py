"""
A cleaned-up file that Git has no copy of can come back for 30 days.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS
from test_yes import say

DAY = 24 * 3600


def find_copies(repo: Repo) -> list[Path]:
    return sorted((repo.path / ".home-keeper/work/cleaned").glob("*"))


def test_a_file_that_git_has_no_copy_of_can_come_back(repo: Repo) -> None:
    repo.commit()
    repo.write("scripts/once.py", "ONCE = 1\n")
    done = repo.keeper("remove", "scripts/once.py")
    assert (done.returncode, done.stderr) == (0, "")
    assert not (repo.path / "scripts/once.py").exists()
    assert "home_keeper.py undo 1" in done.stdout
    assert "scripts/once.py" in repo.keeper("undo").stdout
    assert repo.keeper("undo", "1").returncode == 0
    assert (repo.path / "scripts/once.py").read_text(encoding="utf-8") == "ONCE = 1\n"


def test_a_file_that_git_has_is_removed_without_a_copy(repo: Repo) -> None:
    repo.write("scripts/once.py", "ONCE = 1\n")
    repo.commit()
    done = repo.keeper("remove", "scripts/once.py")
    assert done.returncode == 0
    assert not (repo.path / "scripts/once.py").exists()
    assert "git checkout" in done.stdout
    assert find_copies(repo) == []
    command = done.stdout.strip().rpartition("with: ")[2]
    assert repo.run(*command.split()).returncode == 0
    assert (repo.path / "scripts/once.py").exists()


@pytest.mark.parametrize("how", ["changed", "staged", "on no branch"])
def test_what_no_branch_holds_is_kept(repo: Repo, how: str) -> None:
    repo.write("a.py", "ONCE = 1\n")
    repo.commit()
    if how == "on no branch":
        repo.git("checkout", "-q", "--detach")
        repo.write("a.py", "ONCE = 2\n")
        repo.commit()
    repo.write("a.py", "ONCE = 2\n")
    if how == "staged":
        repo.git("add", "a.py")
    assert repo.keeper("remove", "a.py").returncode == 0
    assert len(find_copies(repo)) == 2
    assert repo.keeper("undo", "1").returncode == 0
    assert (repo.path / "a.py").read_text(encoding="utf-8") == "ONCE = 2\n"


def test_before_a_part_is_cut_a_copy_can_be_kept(repo: Repo) -> None:
    repo.commit()
    repo.write("plan.md", "One.\nTwo.\n")
    done = repo.keeper("copy", "plan.md")
    assert done.returncode == 0
    assert (repo.path / "plan.md").exists()
    repo.write("plan.md", "One.\n")
    refused = repo.keeper("undo", "1")
    assert refused.returncode == 2
    assert "there is a plan.md now" in refused.stderr
    assert (repo.path / "plan.md").read_text(encoding="utf-8") == "One.\n"
    assert repo.keeper("undo", "1", "--to", "old/plan.md").returncode == 0
    assert (repo.path / "old/plan.md").read_text(encoding="utf-8") == "One.\nTwo.\n"


def test_the_list_says_what_there_is_and_until_when(repo: Repo) -> None:
    assert "nothing to undo" in repo.keeper("undo").stdout
    repo.write("a.py", "A = 1\n")
    repo.write("b.md", "B\n")
    repo.keeper("remove", "a.py")
    repo.keeper("copy", "b.md")
    until = time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * DAY))
    first, second = repo.keeper("undo").stdout.splitlines()[-2:]
    assert first.startswith("  2: b.md, copied ")
    assert second.startswith("  1: a.py, removed ")
    assert first.endswith(f"kept until {until}")
    wrong = repo.keeper("undo", "7")
    assert (wrong.returncode, "there is no number 7" in wrong.stderr) == (2, True)


def make_older(repo: Repo, days: float) -> None:
    for file in find_copies(repo):
        os.utime(file, (time.time() - days * DAY, time.time() - days * DAY))


@pytest.mark.parametrize("when", ["a commit", "a message", "the next command"])
def test_after_thirty_days_it_is_gone(repo: Repo, when: str) -> None:
    repo.configure(mode="warn", sweep={"after_reply": True})
    repo.write("a.py", "A = 1\n")
    repo.keeper("remove", "a.py")

    def go_on() -> None:
        if when == "a commit":
            repo.check_staged()
        elif when == "a message":
            say(repo, "Go on")
        else:
            repo.keeper("undo")

    make_older(repo, 29.9)
    go_on()
    assert len(find_copies(repo)) == 2
    make_older(repo, 30.1)
    go_on()
    assert find_copies(repo) == []


def test_how_long_can_be_set(repo: Repo) -> None:
    repo.configure(sweep={"keep_cleaned_days": 2})
    repo.write("a.py", "A = 1\n")
    repo.keeper("remove", "a.py")
    make_older(repo, 2.1)
    repo.keeper("undo")
    assert find_copies(repo) == []


def test_a_copy_outlives_its_worktree(repo: Repo) -> None:
    repo.commit()
    beside = repo.path.parent / "beside"
    repo.git("worktree", "add", "-q", str(beside))
    main, repo.path = repo.path, beside
    repo.write("once.sh", "echo 1\n")
    (repo.path / "once.sh").chmod(0o755)
    assert repo.keeper("remove", "once.sh").returncode == 0
    repo.path = main
    assert "once.sh in ../beside, removed" in repo.keeper("undo").stdout
    repo.git("worktree", "remove", "--force", str(beside))
    assert repo.keeper("undo", "1").returncode == 0
    assert os.access(main / "once.sh", os.X_OK)


@pytest.mark.parametrize(
    "path", ["gone.py", "scripts", "../names.txt", ".git/config", pytest.param("link.py", marks=NEEDS_LINKS)]
)
def test_what_is_no_file_of_the_project_is_left_alone(repo: Repo, path: str) -> None:
    repo.write("scripts/a.py", "A = 1\n")
    (repo.path.parent / "names.txt").write_text("x\n", encoding="utf-8")
    if path == "link.py":
        (repo.path / path).symlink_to("scripts/a.py")
    done = repo.keeper("remove", "scripts/a.py", path)
    assert done.returncode == 1
    assert f"{path} isn't a file of this project" in done.stderr
    assert not (repo.path / "scripts/a.py").exists()
    assert path in ("gone.py", "scripts") or os.path.lexists(repo.path / path)


def test_a_path_counts_from_the_folder_that_the_command_runs_in(repo: Repo) -> None:
    repo.write("scripts/a.py", "A = 1\n")
    repo.write("a.py", "ANOTHER = 1\n")
    main, repo.path = repo.path, repo.path / "scripts"
    assert repo.keeper("remove", "a.py").returncode == 0
    assert (main / "a.py").exists()
    assert not (main / "scripts/a.py").exists()


def test_without_a_place_for_the_copy_the_file_stays(repo: Repo) -> None:
    repo.write("a.py", "A = 1\n")
    repo.write(".home-keeper/work", "in the way\n")
    done = repo.keeper("remove", "a.py")
    assert done.returncode == 1
    assert "no copy could be kept" in done.stderr
    assert (repo.path / "a.py").exists()


def test_it_works_in_a_project_without_home_keeper(bare_repo: Repo) -> None:
    bare_repo.write("a.py", "A = 1\n")
    assert bare_repo.keeper("remove", "a.py").returncode == 0
    assert bare_repo.keeper("undo", "1").returncode == 0
    bare_repo.git("add", "-A")
    assert bare_repo.run("git", "diff", "--cached", "--name-only").stdout.splitlines() == ["a.py"]


# A password or a key


SECRETS = {
    ".env": "PORT=1\n",
    "config/.env.local": "PORT=1\n",
    "server.pem": "x\n",
    "keys/id_ed25519": "x\n",
    "my passwords.txt": "x\n",
    "a.py": "PASSWORD = 'kiln-4711'\n",
    "b.yaml": "db:\n  user: jo\n  password: kiln-4711\n",
    "c.json": '{"apiKey": "kiln-4711"}\n',
    "d.md": "The password is swordfish.\n",
    "e.md": "Wachtwoord: kiln-4711\n",
    "f.md": "| Name | Password |\n| --- | --- |\n| jo | x |\n\nToken | kiln-4711 |\n",
    "g.sh": "curl -H 'Authorization: Bearer kiln-4711' https://kiln.example\n",
    "h.sh": "mysql --password kiln-4711\n",
    "i.txt": "postgres://jo:kiln-4711@db.example/kiln\n",
    "j.txt": "-----BEGIN OPENSSH PRIVATE KEY-----\nx\n",
    "k.txt": f"ghp_{'a1B2c3D4' * 5}\n",
    "l.txt": f"use {'f0e1d2c3' * 4} for the test\n",
    "n.ts": "const dbPassword = 'kiln-4711'\n",
    "o.py": "clientSecret_2 = 'kiln-4711'\n",
    "m.txt": f"{'aB3dE5gH' * 5}\n",
}


@pytest.mark.parametrize("command", ["remove", "copy"])
@pytest.mark.parametrize("path", SECRETS)
def test_a_file_with_a_password_or_key_is_never_copied(repo: Repo, path: str, command: str) -> None:
    repo.write(path, SECRETS[path])
    done = repo.keeper(command, path)
    assert done.returncode == 1
    assert f"{path} may hold a password or a key" in done.stderr
    assert "ask the person" in done.stderr
    assert "An earlier request to clean it up is no yes" in done.stderr
    assert "Once they say yes, do it without this command" in done.stderr
    assert "4711" not in done.stdout + done.stderr
    assert (repo.path / path).exists()
    assert find_copies(repo) == []


def test_what_nobody_can_look_through_is_not_copied(repo: Repo) -> None:
    (repo.path / "kiln.png").write_bytes(b"\x89PNG\0\0")
    repo.write("long.txt", "a line\n" * 800_000)
    done = repo.keeper("remove", "kiln.png", "long.txt")
    assert done.returncode == 1
    assert done.stderr.count("so nobody can tell whether it holds a password or a key") == 2
    assert find_copies(repo) == []


@pytest.mark.parametrize(
    "text",
    [
        "def read_token(token: str) -> None:\n    token = read(name)\n",
        "The passwords are asked at the start. A token is needed.\n",
        "PASSWORD = os.environ['KILN_PASSWORD']\npassword: <your password>\nTOKEN=$KILN_TOKEN\npassword = None\n",
        "Fixed in 3ec2d81a7ac6e8653e06d05588ed496de2ab1f0c. See docs/2026-12-28-the-firing-of-the-second-kiln.md\n",
        "key: glaze\nauthor: Jo\nsecretary: Kim\nspin = 3\nmax_tokens = 4096\n",
    ],
)
def test_ordinary_text_is_copied(repo: Repo, text: str) -> None:
    repo.write("a.txt", text)
    assert repo.keeper("remove", "a.txt").returncode == 0


def test_a_password_that_git_has_already_needs_no_copy(repo: Repo) -> None:
    repo.write("a.py", SECRETS["a.py"])
    repo.commit()
    assert repo.keeper("remove", "a.py").returncode == 0
    assert find_copies(repo) == []


def test_a_damaged_copy_is_left_out(repo: Repo) -> None:
    repo.write("a.py", "A = 1\n")
    repo.keeper("remove", "a.py")
    (repo.path / ".home-keeper/work/cleaned/1.json").write_text(json.dumps([1]), encoding="utf-8")
    assert "nothing to undo" in repo.keeper("undo").stdout


@NEEDS_CLOSED_FILES
def test_an_old_copy_that_cannot_be_deleted_stops_nothing(repo: Repo) -> None:
    repo.write("a.py", "A = 1\n")
    repo.keeper("remove", "a.py")
    make_older(repo, 31)
    folder = repo.path / ".home-keeper/work/cleaned"
    folder.chmod(0o500)  # as in the sandbox of Codex
    try:
        assert repo.check_staged().stderr == ""
        assert repo.keeper("undo").stderr == ""
    finally:
        folder.chmod(0o700)
