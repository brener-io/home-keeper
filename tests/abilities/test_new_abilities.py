"""
What a later version can do for a project, said once when a conversation starts. The abilities here are made up: each
one fits as often as there are files in a folder with its name.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

import pytest
from before_the_split import COPY
from conftest import ROOT, SCRIPT, Repo
from newer import VERSION_LINE, install_from, make_version, renew
from who_says_it import run_under
from with_skills import IN_THE_PROJECT, SILENT, start
from with_try_outs import Tried

LIST = "keeper/abilities/new_in.py"
OWN_SKILLS = "../home/.claude/skills"  # of the person, for every project


def make_ability(name: str, sentence: str = "", skill: str = "home-repair", look: str = "") -> str:
    """
    As a later version would write it.
    """
    sentence = sentence or f"HomeKeeper can use {name}. Here: {{count}}"
    look = look or f"lambda root, config: len(list((root / {name!r}).glob('*')))"
    return f"Ability({name!r}, {sentence!r}, {skill!r}, {look})"


def put_skills(repo: Repo, version: int, brought: dict[int, list[str]], folder: str = IN_THE_PROJECT) -> Path:
    """
    That version among the skills on this computer, with what it and the ones before it brought.
    """
    place = repo.path / folder / "home-repair"
    shutil.rmtree(place, ignore_errors=True)
    shutil.copytree(make_version(repo, version).parent, place)
    text, end, mark = (place / LIST).read_text(encoding="utf-8").rpartition("# from version ")
    lines = "".join(f"NEW_IN[{number}] = tuple([{', '.join(made)}])\n" for number, made in brought.items())
    (place / LIST).write_bytes(f"{text}{lines}{end}{mark}".encode())
    return place / "home_keeper.py"


def bring(repo: Repo, version: int, brought: dict[int, list[str]]) -> None:
    """
    That version, among the skills and as the copy in the project.
    """
    install_from(repo, put_skills(repo, version, brought))


def set_up(repo: Repo, **setup: object) -> None:
    repo.configure(setup={"done": True, **setup})


def fill(repo: Repo, *folders: str, files: int = 1) -> None:
    for folder in folders:
        for number in range(files):
            repo.write(f"{folder}/{number}.txt", "x\n")


def list_offers(told: dict[str, str]) -> list[str]:
    """
    The lines with a number, which are the same for the person and the agent.
    """
    for_person, for_agent = (re.findall(r"^- .*", told[who], re.MULTILINE) for who in ("person", "agent"))
    assert for_person == for_agent
    return for_person


def expect(names: Iterable[str], first: int = 1) -> list[str]:
    return [f"- {number}: HomeKeeper can use {name}. Here: 1." for number, name in enumerate(names, first)]


def find_memory(repo: Repo) -> Path:
    work = repo.path / ".home-keeper/work"
    (memory,) = [file for file in work.glob("*.json") if "paint" in file.read_text(encoding="utf-8")]
    return memory


@pytest.fixture
def walls(shop: Repo) -> Repo:
    """
    A project that was set up before versions wrote down what they asked, with the copy of a later version that can use
    paint.
    """
    set_up(shop)
    fill(shop, "paint")
    bring(shop, 1012, {1012: [make_ability("paint")]})
    return shop


def test_what_a_later_version_can_do_is_said_once_with_its_count(walls: Repo) -> None:
    fill(walls, "paint", files=4)
    told = start(walls)
    assert told["person"].splitlines() == [
        "home-keeper: new since this project was set up:",
        "- 1: HomeKeeper can use paint. Here: 4.",
        "Type /home-repair to see a plan, which changes nothing before your yes. This comes only once.",
    ]
    assert "- 1: HomeKeeper can use paint. Here: 4.\n" in told["agent"]
    assert "At the end of your next reply" in told["agent"]
    assert "they type /home-repair" in told["agent"]
    assert start(walls) == SILENT


# When it comes


def test_what_does_not_fit_waits_until_it_does(walls: Repo) -> None:
    shutil.rmtree(walls.path / "paint")
    assert start(walls) == SILENT
    fill(walls, "paint")
    assert list_offers(start(walls)) == expect(["paint"])


def test_in_the_conversation_that_renews_the_copy_the_older_version_speaks(shop: Repo) -> None:
    set_up(shop, renew_copy=True)
    fill(shop, "paint")
    put_skills(shop, 1012, {1012: [make_ability("paint")]})
    told = start(shop)
    assert "is version 1012 now" in told["person"]
    assert "paint" not in told["agent"] + told["person"]
    assert list_offers(start(shop)) == expect(["paint"])


def test_it_comes_after_a_renewal_by_hand(shop: Repo) -> None:
    set_up(shop)
    fill(shop, "paint")
    done = renew(shop, put_skills(shop, 1012, {1012: [make_ability("paint")]}))
    assert done.returncode == 0, done.stderr
    assert list_offers(start(shop)) == expect(["paint"])


def test_a_colleague_who_got_the_copy_through_git_hears_it_too(walls: Repo) -> None:
    start(walls)
    walls.commit()
    walls.git("clone", "-q", ".", "../clone")
    assert list_offers(start(walls.at(walls.path.parent / "clone"))) == expect(["paint"])


def test_whoever_skipped_versions_hears_what_each_of_them_brought(shop: Repo) -> None:
    set_up(shop)
    fill(shop, "paint", "glue", "nails")
    brought = {1013: ["nails"], 1010: ["paint"], 1011: [], 1012: ["glue"]}
    bring(shop, 1013, {version: [make_ability(name) for name in names] for version, names in brought.items()})
    assert list_offers(start(shop)) == expect(["paint", "glue", "nails"])


def test_after_going_back_only_what_the_older_version_can_do_is_offered(walls: Repo) -> None:
    walls.commit()
    fill(walls, "glue")
    bring(walls, 1013, {1012: [make_ability("paint")], 1013: [make_ability("glue")]})
    walls.git("checkout", "-q", "--", ".home-keeper")
    assert list_offers(start(walls)) == expect(["paint"])


# Only once


def test_a_worktree_says_nothing_that_the_main_folder_said(walls: Repo) -> None:
    walls.commit()
    walls.git("worktree", "add", "-q", "-b", "attic", "../attic")
    attic = walls.at(walls.path.parent / "attic")
    assert list_offers(start(attic)) == expect(["paint"])
    assert start(attic) == SILENT
    assert start(walls) == SILENT


def test_what_is_too_much_at_once_comes_in_the_next_conversation(shop: Repo) -> None:
    names = [f"tool-{number}" for number in range(12)]
    set_up(shop)
    fill(shop, *names)
    bring(shop, 1012, {1012: [make_ability(name) for name in names]})
    assert list_offers(start(shop)) == expect(names[:10])
    assert list_offers(start(shop)) == expect(names[10:], first=11)
    assert start(shop) == SILENT


# What setup asked already


def test_only_what_came_after_the_version_that_setup_wrote_down_is_new(shop: Repo) -> None:
    fill(shop, "paint", "glue")
    bring(shop, 1013, {1012: [make_ability("paint")], 1013: [make_ability("glue")]})
    set_up(shop, asked_up_to=1013)
    assert start(shop) == SILENT
    set_up(shop, asked_up_to=1012)
    assert list_offers(start(shop)) == expect(["glue"])


def test_setup_writes_down_the_version_of_the_copy(walls: Repo) -> None:
    """
    The page that setup follows says where to find the number, and it is there in a copy.
    """
    page = (ROOT / "skills/home-setup/SETTINGS.md").read_text(encoding="utf-8")
    assert re.search(r'^"setup": \{"done": true, .*"asked_up_to": ', page, re.MULTILINE)
    assert "the number after `VERSION =` in `.home-keeper/home_keeper.py`" in " ".join(page.split())
    (number,) = re.findall(r"VERSION = (\d+)", (walls.path / COPY).read_text(encoding="utf-8"))
    set_up(walls, asked_up_to=int(number))
    assert start(walls) == SILENT


# When it is quiet


@pytest.mark.parametrize(
    "settings",
    [{"setup": {"done": False}}, {"setup": {"done": True, "notice_new": False}}, {"mode": "off"}],
)
def test_it_is_quiet_before_setup_is_done_and_when_it_is_off(walls: Repo, settings: dict[str, object]) -> None:
    walls.configure(**{"setup": {"done": True}, **settings})
    assert start(walls) == SILENT
    set_up(walls)
    assert list_offers(start(walls)) == expect(["paint"])


def test_a_commit_that_switches_it_off_says_so(walls: Repo) -> None:
    walls.commit()
    set_up(walls, notice_new=False)
    walls.git("add", "-A")
    assert "setup.notice_new is off" in walls.apart("check", "--staged").stdout


@pytest.mark.parametrize("more", [{"source": "resume"}, {"source": "compact"}, {"agent_id": "helper"}])
def test_it_waits_for_a_start_where_the_person_reads_it(walls: Repo, more: dict[str, str]) -> None:
    assert start(walls, **more) == SILENT
    assert list_offers(start(walls)) == expect(["paint"])


def test_a_session_that_an_agent_started_hears_nothing(walls: Repo) -> None:
    event = walls.describe("SessionStart", {"session_id": "b", "source": "startup"})
    assert run_under(walls, ["claude", "zsh", "codex"], sys.executable, COPY, "hook", stdin=event) == (0, "", "")
    assert list_offers(start(walls)) == expect(["paint"])


def test_a_try_out_hears_nothing(tried: Tried) -> None:
    """
    Also when somebody finished the setup in it.
    """
    for repo in (tried.there, tried.mine):
        start_file = put_skills(repo, 1012, {1012: [make_ability("paint")]})
        done = repo.run(sys.executable, str(start_file), "install", ".", "--without-hooks")
        assert done.returncode == 0, done.stderr
        fill(repo, "paint")
        set_up(repo)
    assert start(tried.there) == SILENT
    assert list_offers(start(tried.mine)) == expect(["paint"])


@pytest.mark.parametrize("version", [0, 1011])
def test_nothing_is_offered_that_the_skills_here_are_too_old_for(shop: Repo, version: int) -> None:
    """
    With 0 there are no skills here at all.
    """
    fill(shop, "paint")
    brought = {1012: [make_ability("paint")]}
    bring(shop, 1012, brought)
    set_up(shop)
    shutil.rmtree(shop.path / IN_THE_PROJECT)
    if version:
        put_skills(shop, version, {}, OWN_SKILLS)
    assert start(shop) == SILENT
    put_skills(shop, 1012, brought, OWN_SKILLS)
    assert list_offers(start(shop)) == expect(["paint"])


# What can go wrong


@pytest.mark.parametrize("kept", ["<<<<", "[]", '{"paint": "one"}'])
def test_with_a_damaged_memory_it_waits_for_the_next_conversation(walls: Repo, kept: str) -> None:
    start(walls)
    find_memory(walls).write_text(kept, encoding="utf-8")
    assert start(walls) == SILENT
    assert list_offers(start(walls)) == expect(["paint"])


@pytest.mark.parametrize(
    "wrong",
    [
        {"sentence": "HomeKeeper can use paint. " * 400},
        {"look": "lambda root, config: 1 // 0"},
        {"look": "lambda root, config: len((root / 'gone').read_text())"},
    ],
    ids=["no-room", "a-mistake", "no-file"],
)
def test_what_can_not_be_said_is_not_marked_as_said(walls: Repo, wrong: dict[str, str]) -> None:
    bring(walls, 1013, {1012: [make_ability("paint", **wrong)]})
    assert start(walls) == SILENT
    bring(walls, 1014, {1012: [make_ability("paint")]})
    assert list_offers(start(walls)) == expect(["paint"])


def test_it_is_quiet_where_it_cannot_remember_that_it_spoke(walls: Repo) -> None:
    start(walls)
    memory = find_memory(walls)
    memory.unlink()
    memory.mkdir()
    assert start(walls) == SILENT


# What a version has to say about itself


def find_unnamed_version(start_file: Path) -> str:
    """
    A version that says neither what it brought nor that it brought nothing, or that names a later one.
    """
    (version,) = VERSION_LINE.findall(start_file.read_text(encoding="utf-8"))
    ask = "import json; from keeper.abilities.new_in import NEW_IN; print(json.dumps(sorted(NEW_IN)))"
    done = subprocess.run(
        [sys.executable, "-c", ask], cwd=start_file.parent, capture_output=True, encoding="utf-8", check=True
    )
    named = json.loads(done.stdout)
    if named and named[-1] == int(version):
        return ""
    return f"NEW_IN in {LIST} needs a line for version {version}: what it can do now, or () for nothing new."


def test_this_version_says_what_it_brought() -> None:
    assert not find_unnamed_version(SCRIPT)


def test_a_version_that_does_not_say_what_it_brought_is_found(shop: Repo) -> None:
    assert "a line for version 1012" in find_unnamed_version(put_skills(shop, 1012, {}))
    assert "a line for version 1012" in find_unnamed_version(put_skills(shop, 1012, {1013: []}))
    assert not find_unnamed_version(put_skills(shop, 1012, {1012: []}))
    assert not find_unnamed_version(put_skills(shop, 1012, {1012: [make_ability("paint")]}))


# What to type


@pytest.mark.parametrize(("tool", "command"), [("claude", "/home-repair"), ("codex", "$home-repair")])
def test_each_tool_gets_its_own_command(walls: Repo, tool: str, command: str) -> None:
    event = walls.describe("SessionStart", {"session_id": "b", "source": "startup"})
    _, output, _ = run_under(walls, [tool], sys.executable, COPY, "hook", stdin=event)
    answer = json.loads(output)
    assert f"Type {command} to see" in answer["systemMessage"]
    assert f"they type {command} to see" in answer["hookSpecificOutput"]["additionalContext"]


def test_with_several_skills_each_one_has_its_numbers(shop: Repo) -> None:
    set_up(shop)
    fill(shop, "paint", "glue", "nails")
    made = [make_ability("paint"), make_ability("glue", skill="home-setup"), make_ability("nails")]
    bring(shop, 1012, {1012: made})
    assert "\nType /home-repair for 1 and 3 or /home-setup for 2 to see a plan" in start(shop)["person"]
