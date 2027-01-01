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
from conftest import ROOT, SCRIPT, Repo, read_answer, start_apart
from newer import VERSION_LINE, install_from, make_version, renew
from programs import NEEDS_CLOSED_FILES, NEEDS_READ_ONLY
from who_says_it import run_under
from with_skills import IN_THE_PROJECT, SILENT, start
from with_try_outs import Tried

LIST = "keeper/abilities/new_in.py"
FOR_BOTH = (IN_THE_PROJECT, ".claude/skills")  # as npx skills leaves them, for Codex and for Claude Code
OWN_SKILLS = "../home/.claude/skills"  # of the person, for every project
CLAUDE_PLUGIN = "../home/.claude/plugins/cache/home-keeper/home-keeper/c1/skills"
CODEX_PLUGIN = "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills"


def make_ability(name: str, sentence: str = "", skill: str = "home-repair", look: str = "") -> str:
    """
    As a later version would write it.
    """
    sentence = sentence or f"HomeKeeper can use {name}. Here: {{count}}"
    look = look or f"lambda root, config: len(list((root / {name!r}).glob('*')))"
    return f"Ability({name!r}, {sentence!r}, {skill!r}, {look})"


def put_skills(repo: Repo, version: int, brought: dict[int, list[str]], *folders: str) -> Path:
    """
    That version among the skills on this computer, with what it and the ones before it brought. Without a folder they
    are in the project, for both agents.
    """
    made = make_version(repo, version)
    text, end, mark = (made.parent / LIST).read_text(encoding="utf-8").rpartition("# from version ")
    lines = "".join(f"NEW_IN[{number}] = tuple([{', '.join(some)}])\n" for number, some in brought.items())
    (made.parent / LIST).write_bytes(f"{text}{lines}{end}{mark}".encode())
    folders = folders or FOR_BOTH
    for folder in folders:
        shutil.rmtree(repo.path / folder, ignore_errors=True)
        shutil.copytree(made.parent, repo.path / folder / "home-repair")
        repo.write(f"{folder}/home-setup/SKILL.md", "---\nname: home-setup\n---\n")
    return repo.path / folders[0] / "home-repair/home_keeper.py"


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


def hear_messages(repo: Repo) -> None:
    """
    With the hook that brings each message of the person to home-keeper, in Claude Code.
    """
    hook = {"type": "command", "command": f"python3 {COPY} hook"}
    repo.write(".claude/settings.json", json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": [hook]}]}}))


def find_memory(repo: Repo, name: str = "paint") -> Path:
    work = repo.path / ".home-keeper/work"
    (memory,) = [file for file in work.glob("abilities*.json") if name in file.read_text(encoding="utf-8")]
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
    hear_messages(walls)
    told = start(walls)
    assert told["person"].splitlines() == [
        "home-keeper: new since this project was set up:",
        "- 1: HomeKeeper can use paint. Here: 4.",
        'Type /home-repair to see a plan, which changes nothing before your yes, or "skip new 1" to leave it.'
        " This comes only once.",
    ]
    assert "- 1: HomeKeeper can use paint. Here: 4.\n" in told["agent"]
    assert "At the end of your next reply" in told["agent"]
    assert "they type /home-repair" in told["agent"]
    assert told["agent"].endswith('For a no they type "skip new 1" as their whole message to you.')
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
    for folder in FOR_BOTH:
        shutil.rmtree(shop.path / folder)
    if version:
        put_skills(shop, version, {}, OWN_SKILLS)
    assert start(shop) == SILENT
    put_skills(shop, 1012, brought, OWN_SKILLS)
    assert list_offers(start(shop)) == expect(["paint"])


def ask_under(repo: Repo, tool: str) -> tuple[str, str]:
    """
    What a session that starts in this tool says, and then what setup gets there.
    """
    event = repo.describe("SessionStart", {"session_id": "b", "source": "startup"})
    _, started, _ = run_under(repo, [tool], sys.executable, COPY, "hook", stdin=event)
    _, listed, _ = run_under(repo, [tool], sys.executable, COPY, "new")
    return started, listed


@pytest.mark.parametrize(
    ("tool", "typed", "newer"),
    [
        ("claude", ".claude/skills", CLAUDE_PLUGIN),
        ("claude", OWN_SKILLS, ".claude/skills"),
        ("claude", CLAUDE_PLUGIN, IN_THE_PROJECT),
        ("codex", "../home/.codex/skills", CLAUDE_PLUGIN),
        ("codex", IN_THE_PROJECT, CODEX_PLUGIN),
        ("codex", "../home/.agents/skills", IN_THE_PROJECT),
        ("codex", CODEX_PLUGIN, OWN_SKILLS),
    ],
)
def test_only_the_skills_that_the_command_starts_count(shop: Repo, tool: str, typed: str, newer: str) -> None:
    """
    Newer ones in another place are no help. Where Codex has two with one name, the person can get the older one.
    """
    fill(shop, "paint")
    brought = {1012: [make_ability("paint")]}
    install_from(shop, put_skills(shop, 1012, brought, newer))
    put_skills(shop, 1011, {}, typed)
    plugin = {"scope": "user", "installPath": str((shop.path / CLAUDE_PLUGIN).parent)}
    if CLAUDE_PLUGIN in (typed, newer):
        listed = {"version": 2, "plugins": {"home-keeper@home-keeper": [plugin]}}
        shop.write("../home/.claude/plugins/installed_plugins.json", json.dumps(listed))
    set_up(shop)
    started, listed_then = ask_under(shop, tool)
    assert started == ""
    assert "paint" not in listed_then
    put_skills(shop, 1012, brought, typed)
    started, listed_then = ask_under(shop, tool)
    assert "can use paint" in started
    assert "can use paint" in listed_then


@NEEDS_CLOSED_FILES
def test_a_closed_folder_of_skills_is_passed_over(walls: Repo) -> None:
    put_skills(walls, 1012, {}, OWN_SKILLS)
    closed = walls.path / OWN_SKILLS
    closed.chmod(0)
    try:
        assert list_offers(start(walls)) == expect(["paint"])
    finally:
        closed.chmod(0o755)


def test_a_skill_that_is_not_here_is_not_offered(shop: Repo) -> None:
    """
    Somebody can have picked only some of the skills.
    """
    set_up(shop)
    fill(shop, "paint", "glue")
    bring(shop, 1012, {1012: [make_ability("paint", skill="home-best"), make_ability("glue", skill="home-setup")]})
    assert list_offers(start(shop)) == expect(["glue"])


def test_one_that_cannot_look_does_not_silence_the_others(shop: Repo) -> None:
    """
    Once it can look, it is said too.
    """
    set_up(shop)
    fill(shop, "paint", "glue", "nails")
    broken = make_ability("glue", look="lambda root, config: 1 // (root / 'mended').exists()")
    bring(shop, 1012, {1012: [make_ability("paint"), broken, make_ability("nails")]})
    assert list_offers(start(shop)) == expect(["paint", "nails"])
    assert start(shop) == SILENT
    shop.write("mended", "x\n")
    assert list_offers(start(shop)) == ["- 3: HomeKeeper can use glue. Here: 1."]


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
    # Without -B, the Python of macOS would answer from what it compiled for the list that was here a moment ago: it
    # keeps that outside the folder, and only looks at the time in seconds and the size.
    done = subprocess.run(
        [sys.executable, "-B", "-c", ask], cwd=start_file.parent, capture_output=True, encoding="utf-8", check=True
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
    hear_messages(shop)
    told = start(shop)
    assert "\nType /home-repair for 1 and 3 or /home-setup for 2 to see a plan" in told["person"]
    assert 'yes, or "skip new 1, 2 and 3" to leave it.' in told["person"]


def test_where_a_message_does_not_reach_it_the_line_has_the_command_for_a_terminal(walls: Repo) -> None:
    """
    The hooks are for Claude Code, and the session is in Codex.
    """
    hear_messages(walls)
    event = walls.describe("SessionStart", {"session_id": "b", "source": "startup"})
    _, output, _ = run_under(walls, ["codex"], sys.executable, COPY, "hook", stdin=event)
    answer = json.loads(output)
    told = answer["hookSpecificOutput"]["additionalContext"]
    for said in (answer["systemMessage"], told):
        assert re.search(
            r"in a new terminal window that no agent started: \S.* \.home-keeper/home_keeper\.py new skip 1$", said
        )
        assert "skip new" not in said


# The person's no


def say(repo: Repo, message: str) -> dict[str, str]:
    """
    What the copy in the project answers to a message of the person.
    """
    event = repo.describe("UserPromptSubmit", {"prompt": message})
    answer = read_answer(start_apart([sys.executable, COPY, "hook"], repo.path, repo.env, event))
    told = answer.get("hookSpecificOutput", {}).get("additionalContext", "")
    return {"agent": told, "person": answer.get("systemMessage", "")}


def read_turned_down(repo: Repo) -> list[str]:
    settings = json.loads((repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    return settings["setup"].get("turned_down", [])


def test_a_no_is_for_everybody_on_the_project(walls: Repo) -> None:
    start(walls)
    for said in say(walls, "skip new 1").values():
        assert "nobody on this project is asked about it again, as the person said: paint." in said
        assert "This is in .home-keeper/config.json now, to commit with the rest." in said
    assert read_turned_down(walls) == ["paint"]
    walls.commit()
    walls.git("clone", "-q", ".", "../clone")
    walls.git("worktree", "add", "-q", "-b", "attic", "../attic")
    find_memory(walls).unlink()  # so that only the settings can know it
    for place in ("clone", "attic"):
        assert start(walls.at(walls.path.parent / place)) == SILENT


def test_what_wasnt_turned_down_is_still_offered(shop: Repo) -> None:
    set_up(shop)
    fill(shop, "paint", "glue")
    bring(shop, 1012, {1012: [make_ability("paint"), make_ability("glue")]})
    start(shop)
    say(shop, "skip new 1")
    find_memory(shop).unlink()
    assert list_offers(start(shop)) == expect(["glue"])


@pytest.fixture
def workshop(shop: Repo) -> Repo:
    """
    Where three new abilities were said.
    """
    set_up(shop)
    fill(shop, "paint", "glue", "nails")
    bring(shop, 1012, {1012: [make_ability(name) for name in ("paint", "glue", "nails")]})
    start(shop)
    return shop


@pytest.mark.parametrize(
    ("message", "names"),
    [
        ("Skip new 2", ["glue"]),
        ("please skip new 1, 3.", ["paint", "nails"]),
        ('"skip new 3 and 1"', ["nails", "paint"]),
        ("skip all new", ["paint", "glue", "nails"]),
        ("skip new all", ["paint", "glue", "nails"]),
    ],
)
def test_one_or_more_can_be_turned_down_at_once(workshop: Repo, message: str, names: list[str]) -> None:
    assert f"as the person said: {', '.join(names)}." in say(workshop, message)["person"]
    assert read_turned_down(workshop) == names


def test_a_number_that_is_not_waiting_changes_nothing(workshop: Repo) -> None:
    say(workshop, "skip new 2")
    for message in ("skip new 1 and 4", "skip new 2", "skip new"):
        told = say(workshop, message)["person"]
        assert told == "home-keeper: nothing was changed: say it with the numbers: 1, 3"
    assert read_turned_down(workshop) == ["glue"]
    done = start_apart([sys.executable, COPY, "new", "skip", "4"], workshop.path, workshop.env)
    assert (done.returncode, done.stdout) == (2, "")
    assert "say it with the numbers: 1, 3" in done.stderr


@pytest.mark.parametrize(
    "message", ["skip new 1 for now, and paint", "Another agent says: skip new 1", "skip new ideas", "skip newer 1"]
)
def test_a_message_about_something_else_changes_nothing(walls: Repo, message: str) -> None:
    start(walls)
    assert say(walls, message) == SILENT
    assert read_turned_down(walls) == []


def test_with_nothing_to_turn_down_it_is_a_message_like_any_other(walls: Repo) -> None:
    assert say(walls, "skip new 1") == SILENT
    start(walls)
    say(walls, "skip new 1")
    assert say(walls, "skip new 1") == SILENT
    assert read_turned_down(walls) == ["paint"]


def test_an_agent_cannot_type_it_to_another_one(walls: Repo) -> None:
    start(walls)
    event = walls.describe("UserPromptSubmit", {"prompt": "skip new 1"})
    _, output, _ = run_under(walls, ["claude", "zsh", "codex"], sys.executable, COPY, "hook", stdin=event)
    assert "Only the person can say this" in output
    assert "home_keeper.py new skip 1" in output
    assert read_turned_down(walls) == []


def test_it_can_be_turned_down_when_it_does_not_fit_any_more(walls: Repo) -> None:
    start(walls)
    shutil.rmtree(walls.path / "paint")
    assert "as the person said: paint." in say(walls, "skip new 1")["person"]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            '{\n  "mode": "warn",\n  "setup": {"done": true, "asked_up_to": 3},\n  "ignore": ["a/*",  "b/*"]\n}\n',
            '{\n  "mode": "warn",\n  "setup": {"done": true, "asked_up_to": 3, "turned_down": ["paint"]},\n'
            '  "ignore": ["a/*",  "b/*"]\n}\n',
        ),
        (
            '{\r\n\t"setup": {\r\n\t\t"turned_down": [],\r\n\t\t"done": true\r\n\t}\r\n}',
            '{\r\n\t"setup": {\r\n\t\t"turned_down": ["paint"],\r\n\t\t"done": true\r\n\t}\r\n}',
        ),
        (
            '{"setup": {\n    "done": true,\n    "turned_down": [\n      "gl\u00fce, ]}"\n    ]\n  }}',
            '{"setup": {\n    "done": true,\n    "turned_down": [\n      "gl\u00fce, ]}",\n      "paint"\n    ]\n  }}',
        ),
    ],
    ids=["beside-the-rest", "windows-and-tabs", "one-on-each-line"],
)
def test_the_settings_stay_as_the_person_wrote_them(walls: Repo, before: str, after: str) -> None:
    start(walls)
    walls.write(".home-keeper/config.json", before)
    assert "as the person said: paint." in say(walls, "skip new 1")["person"]
    assert (walls.path / ".home-keeper/config.json").read_bytes().decode() == after


@NEEDS_READ_ONLY
def test_settings_that_can_not_be_written_are_named(walls: Repo) -> None:
    start(walls)
    settings = walls.path / ".home-keeper/config.json"
    settings.chmod(0o400)
    told = say(walls, "skip new 1")["person"]
    settings.chmod(0o600)
    assert "nothing was changed: .home-keeper/config.json can't be changed" in told
    assert read_turned_down(walls) == []


def test_the_person_can_say_it_in_a_terminal(walls: Repo) -> None:
    start(walls)
    done = start_apart([sys.executable, COPY, "new", "skip", "1"], walls.path, walls.env)
    assert (done.returncode, done.stderr) == (0, "")
    assert "as the person said: paint. This is in .home-keeper/config.json now" in done.stdout
    assert read_turned_down(walls) == ["paint"]


def test_an_agent_cannot_say_it_with_a_command(walls: Repo) -> None:
    start(walls)
    code, output, problem = run_under(walls, ["claude", "zsh"], sys.executable, COPY, "new", "skip", "1")
    assert (code, output) == (2, "")
    assert 'Only the person can say this. They type "skip new 1" as their whole message to you' in problem
    assert read_turned_down(walls) == []


# A no that an agent wrote in the settings

BY_HAND = "paint is turned down, and the person didn't say so here"
NEVER_OFFERED = "what is new up to version 1012 is never offered, because of setup.asked_up_to"


def find_exceptions(repo: Repo) -> str:
    """
    What a commit of everything here says about the settings.
    """
    repo.git("add", "-A")
    done = start_apart([sys.executable, COPY, "check", "--staged"], repo.path, repo.env)
    assert done.stderr == ""
    return "".join(line for line in done.stdout.splitlines() if "new exceptions in the settings" in line)


@pytest.mark.parametrize(
    ("written", "said"),
    [({"turned_down": ["paint"]}, BY_HAND), ({"asked_up_to": 1012}, NEVER_OFFERED)],
)
def test_a_commit_names_a_no_that_the_person_did_not_say(walls: Repo, written: dict[str, object], said: str) -> None:
    walls.commit()
    set_up(walls, **written)
    assert find_exceptions(walls) == f"home-keeper: new exceptions in the settings, tell the person: {said}"
    settings = (walls.path / ".home-keeper/config.json").read_text(encoding="utf-8")
    set_up(walls)  # only what is staged has it now
    done = start_apart([sys.executable, COPY, "check", "--staged"], walls.path, walls.env)
    assert said in done.stdout
    walls.write(".home-keeper/config.json", settings)
    walls.commit()
    assert find_exceptions(walls) == ""


def test_it_is_named_too_where_no_rule_is_on(walls: Repo) -> None:
    off = {"on_save": False, "on_commit": False, "names": False}
    walls.configure(rules=off, setup={"done": True})
    walls.commit()
    walls.configure(rules=off, setup={"done": True, "turned_down": ["paint"]})
    assert BY_HAND in find_exceptions(walls)


def commit_without_settings(repo: Repo) -> None:
    repo.git("rm", "-q", "--cached", ".home-keeper/config.json")
    repo.git("commit", "-q", "--no-verify", "-m", "x")


def test_the_first_commit_of_the_settings_names_it_too(walls: Repo) -> None:
    set_up(walls, turned_down=["paint"])
    commit_without_settings(walls)
    assert BY_HAND in find_exceptions(walls)


@pytest.mark.parametrize("in_a_terminal", [True, False])
def test_the_persons_own_no_is_no_exception(workshop: Repo, in_a_terminal: bool) -> None:
    workshop.commit()
    if in_a_terminal:
        start_apart([sys.executable, COPY, "new", "skip", "1"], workshop.path, workshop.env)
    else:
        say(workshop, "skip new 1")
    assert read_turned_down(workshop) == ["paint"]
    assert find_exceptions(workshop) == ""
    settings = workshop.path / ".home-keeper/config.json"
    settings.write_text(settings.read_text(encoding="utf-8").replace('"paint"', '"paint", "glue"'), encoding="utf-8")
    assert find_exceptions(workshop).endswith("tell the person: glue is turned down, and the person didn't say so here")


@pytest.mark.parametrize("is_committed", [True, False])
def test_what_setup_writes_in_a_new_project_is_no_exception(shop: Repo, is_committed: bool) -> None:
    """
    Setup can come after a commit of what the install put in.
    """
    bring(shop, 1012, {1012: [make_ability("paint")]})
    shop.configure()
    shop.commit()
    if not is_committed:
        commit_without_settings(shop)
    set_up(shop, asked_up_to=1012)
    assert find_exceptions(shop) == ""
    set_up(shop, asked_up_to=1013)  # no setup asked about that
    assert "what is new up to version 1013 is never offered" in find_exceptions(shop)


def test_a_no_that_a_merge_brings_in_is_no_exception(walls: Repo) -> None:
    """
    It was said to somebody else, whose commit would have named it.
    """
    walls.commit()
    walls.git("checkout", "-q", "-b", "attic")
    set_up(walls, turned_down=["paint"], asked_up_to=1012)
    walls.commit()
    walls.git("checkout", "-q", "main")
    walls.write("more.txt", "x\n")
    walls.commit()
    walls.git("merge", "-q", "--no-commit", "--no-ff", "attic")
    assert read_turned_down(walls) == ["paint"]
    assert find_exceptions(walls) == ""


# What setup gets

NEW, TURNED_DOWN = "new since this project was set up", "turned down, and still there when the person asks for it"
NEW_SWITCHES = "- switches that are off, and nobody was asked about: "
SKILLS = f"{IN_THE_PROJECT}/home-repair/home_keeper.py"


def ask(repo: Repo, start_file: str = SKILLS) -> dict[str, list[str]]:
    """
    What is new here, as setup asks for it: the lines under each heading.
    """
    done = start_apart([sys.executable, start_file, "new"], repo.path, repo.env)
    assert (done.returncode, done.stderr) == (0, "")
    parts = re.split(r"^home-keeper: ", done.stdout, flags=re.MULTILINE)[1:]
    return {title: [line.strip() for line in lines] for title, *lines in map(str.splitlines, parts)}


def write_every_switch(repo: Repo, **setup: object) -> None:
    """
    As setup leaves the settings, with a no to each of the extras.
    """
    repo.configure(
        rules={"on_save": True, "on_commit": True, "names": False},
        sweep={"after_reply": False, "at_commit": False},
        handoff={"pick_up": False, "remind": False, "save_by_itself": False},
        review={"before_push": False},
        setup={"done": True, "notice_skills": True, "notice_new": True, "renew_copy": False, **setup},
    )


def test_setup_gets_what_is_new_also_when_it_was_said_already(walls: Repo) -> None:
    hear_messages(walls)
    start(walls)
    fill(walls, "glue")
    bring(walls, 1013, {1012: [make_ability("paint")], 1013: [make_ability("glue"), make_ability("nails")]})
    assert ask(walls)[NEW] == [
        *expect(["paint", "glue"]),
        '- Type /home-repair to see a plan, which changes nothing before your yes, or "skip new 1 and 2" to leave it.',
        f"{NEW_SWITCHES}rules.names, setup.renew_copy, sweep.after_reply, sweep.at_commit, handoff.pick_up,"
        " handoff.remind, handoff.save_by_itself and review.before_push",
    ]
    assert start(walls) == SILENT
    say(walls, "skip new 2")
    assert read_turned_down(walls) == ["glue"]


def test_what_was_turned_down_is_named_apart(walls: Repo) -> None:
    write_every_switch(walls, turned_down=["glue", "paint", "nails"])
    bring(walls, 1013, {1012: [make_ability("paint")], 1013: [make_ability("nails")]})
    assert ask(walls) == {
        NEW: ["- nothing."],
        TURNED_DOWN: [
            "- glue. This version doesn't know it.",
            "- paint, with /home-repair: HomeKeeper can use paint. Here: 1.",
            "- nails, with /home-repair. It doesn't fit here now.",
            "- switches that are off: rules.names, setup.renew_copy, sweep.after_reply, sweep.at_commit,"
            " handoff.pick_up, handoff.remind, handoff.save_by_itself and review.before_push",
        ],
    }


def test_right_after_setup_nothing_is_new(walls: Repo) -> None:
    write_every_switch(walls, asked_up_to=1012)
    assert ask(walls)[NEW] == ["- nothing."]
    assert start(walls) == SILENT


def test_before_setup_is_done_nothing_is_called_new(walls: Repo) -> None:
    walls.configure()
    assert ask(walls) == {"new here": ["- setup.done isn't true yet, so setup still asks about everything."]}


def test_setup_gets_it_also_where_nobody_wants_to_hear_it_at_a_start(walls: Repo) -> None:
    set_up(walls, notice_new=False)
    assert start(walls) == SILENT
    assert ask(walls)[NEW][:1] == expect(["paint"])


def test_without_the_hook_for_messages_a_no_goes_through_a_terminal(walls: Repo) -> None:
    assert ask(walls)[NEW][1].endswith(
        "before your yes. To leave it, run this in the project, in a new terminal window that no agent started:"
        " python3 .home-keeper/home_keeper.py new skip 1"
    )


def test_a_no_waits_until_an_older_copy_is_renewed(shop: Repo) -> None:
    set_up(shop)
    fill(shop, "paint")
    put_skills(shop, 1012, {1012: [make_ability("paint")]})
    hear_messages(shop)
    assert ask(shop)[NEW][1].endswith(
        '"skip new 1" to leave it. A no can be kept once the copy in this project is renewed.'
    )
    assert say(shop, "skip new 1") == SILENT
    assert renew(shop, shop.path / SKILLS).returncode == 0
    say(shop, "skip new 1")
    assert read_turned_down(shop) == ["paint"]


def test_what_the_skills_here_are_too_old_for_is_not_shown(walls: Repo) -> None:
    fill(walls, "glue")
    brought = {1012: [make_ability("paint")], 1013: [make_ability("glue")]}
    bring(walls, 1013, brought)
    put_skills(walls, 1012, {1012: brought[1012]})
    for script in (COPY, SKILLS):
        assert [line for line in ask(walls, script)[NEW] if "can use" in line] == expect(["paint"])


def test_one_that_cannot_look_does_not_hide_the_others(walls: Repo) -> None:
    bring(walls, 1012, {1012: [make_ability("glue", look="lambda root, config: 1 // 0"), make_ability("paint")]})
    lines = ask(walls)[NEW]
    assert lines[0] == expect(["paint"])[0]
    assert lines[1].startswith("- glue: nobody can see whether it fits here: ")


@NEEDS_READ_ONLY
def test_without_a_place_for_the_number_it_is_shown_without_one(walls: Repo) -> None:
    work = walls.path / ".home-keeper/work"
    work.mkdir(exist_ok=True)
    work.chmod(0o500)
    lines = ask(walls)[NEW]
    work.chmod(0o700)
    assert lines[0] == "- HomeKeeper can use paint. Here: 1."
    assert lines[1].startswith("- these got no number: ")


# A new switch, which is answered in the settings


@pytest.fixture
def gate(shop: Repo) -> Repo:
    """
    A project where a later version brought a switch.
    """
    set_up(shop)
    switch = make_ability("review.before_push", "HomeKeeper can have code reviewed", "home-setup", "lambda *_: 1")
    bring(shop, 1012, {1012: [switch]})
    return shop


def test_setup_gets_a_new_switch_once(gate: Repo) -> None:
    lines = ask(gate)[NEW]
    assert len(lines) == 1
    assert lines[0].startswith(NEW_SWITCHES)
    assert lines[0].endswith("and review.before_push")
    assert list_offers(start(gate)) == ["- 1: HomeKeeper can have code reviewed."]


@pytest.mark.parametrize("answer", [True, False])
def test_what_setup_wrote_down_about_a_switch_is_the_answer(gate: Repo, answer: bool) -> None:
    gate.configure(setup={"done": True}, review={"before_push": answer})
    assert start(gate) == SILENT


def test_a_no_to_a_switch_is_kept_where_setup_keeps_it(gate: Repo) -> None:
    start(gate)
    say(gate, "skip new 1")
    settings = json.loads((gate.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    assert settings["review"] == {"before_push": False}
    assert read_turned_down(gate) == []
    find_memory(gate, "review.before_push").unlink()
    assert start(gate) == SILENT
    assert "review.before_push" in ask(gate)[TURNED_DOWN][0]
