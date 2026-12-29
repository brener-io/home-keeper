"""
A copy in a project that is renewed when a session starts, from the skills on that computer.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from before_the_split import COPY
from conftest import SCRIPT, Repo, start_apart
from newer import NOW, install_from, make_version
from programs import NEEDS_LINKS, NEEDS_READ_ONLY
from windows import Window

SILENT = {"agent": "", "person": ""}
IN_THE_PROJECT = ".agents/skills"


@pytest.fixture
def shop(repo: Repo) -> Repo:
    """
    A project with a copy of this version and the switch on, on a computer without any skills.
    """
    home = repo.path.parent / "home"
    home.mkdir()
    repo.set_home(home)
    install_from(repo, SCRIPT)
    switch(repo, on=True)
    repo.commit()
    return repo


def switch(repo: Repo, *, on: bool) -> None:
    repo.configure(setup={"done": True, "renew_copy": on})


def put_skills(repo: Repo, version: int = 12, folder: str | Path = IN_THE_PROJECT) -> Path:
    """
    The skill that has the script, as another version of the skills would bring it.
    """
    place = repo.path / folder / "home-repair"
    shutil.rmtree(place, ignore_errors=True)
    shutil.copytree(make_version(repo, version).parent, place)
    return place / SCRIPT.name


def start(repo: Repo, source: str = "startup", **more: object) -> dict[str, str]:
    """
    What the copy in the project answers when a session starts.
    """
    event = repo.describe("SessionStart", {"session_id": "a1", "source": source, **more})
    done = start_apart([sys.executable, COPY, "hook"], repo.path, repo.env, event)
    assert (done.returncode, done.stderr) == (0, "")
    answer = json.loads(done.stdout) if done.stdout else {}
    output = answer.get("hookSpecificOutput", {})
    return {"agent": output.get("additionalContext", ""), "person": answer.get("systemMessage", "")}


def read_version(repo: Repo) -> int:
    """
    Of every part of the copy.
    """
    (start_file,) = [
        line for line in (repo.path / COPY).read_text(encoding="utf-8").splitlines() if "VERSION =" in line
    ]
    version = int(start_file.split()[-1])
    modules = (repo.path / ".home-keeper/keeper").glob("*.py")
    mark = f"# from version {version}\n".encode()
    assert version == NOW or all(module.read_bytes().endswith(mark) for module in modules)
    return version


def test_a_newer_version_among_the_skills_renews_the_copy_and_one_line_says_so(shop: Repo) -> None:
    put_skills(shop, 12)
    before = shop.run("git", "log", "--oneline").stdout
    told = start(shop)
    assert read_version(shop) == 12
    (line,) = told["person"].splitlines()
    assert "is version 12 now" in line
    assert f"It was version {NOW}." in line
    assert "The change is there to commit." in line
    assert line.removeprefix("home-keeper: ") in told["agent"]
    assert "only when the person asks" in told["agent"]
    assert shop.run("git", "log", "--oneline").stdout == before
    assert shop.run("git", "diff", "--cached", "--name-only").stdout == ""
    assert not list((shop.path / IN_THE_PROJECT).rglob("__pycache__"))
    assert start(shop) == SILENT


# When it does nothing


def check_nothing_happens(repo: Repo, source: str = "startup", **more: object) -> None:
    before = read_version(repo)
    assert start(repo, source, **more) == SILENT
    assert read_version(repo) == before


def test_it_is_off_until_somebody_switches_it_on(shop: Repo) -> None:
    put_skills(shop)
    shop.configure(setup={"done": True})
    check_nothing_happens(shop)
    switch(shop, on=False)
    check_nothing_happens(shop)
    shop.configure(mode="off", setup={"done": True, "renew_copy": True})
    check_nothing_happens(shop)


def test_without_skills_or_a_newer_version_it_says_nothing(shop: Repo) -> None:
    check_nothing_happens(shop)
    put_skills(shop, NOW)
    check_nothing_happens(shop)
    install_from(shop, make_version(shop, 13))
    put_skills(shop, 12)
    check_nothing_happens(shop)


def test_a_script_without_a_version_is_never_taken(shop: Repo) -> None:
    start_file = put_skills(shop)
    start_file.write_text("print('from long ago')\n", encoding="utf-8")
    check_nothing_happens(shop)


@pytest.mark.parametrize("content", [b"\xff\xfe\x00 no text", b"", b"VERSION = twelve\n"])
def test_a_start_file_that_is_no_script_stops_nothing(shop: Repo, content: bytes) -> None:
    put_skills(shop).write_bytes(content)
    promise = shop.path / IN_THE_PROJECT / "home-repair/keeper/copied.json"
    assert not promise.exists()
    check_nothing_happens(shop)


@pytest.mark.parametrize("source", ["resume", "compact"])
def test_a_session_that_goes_on_renews_nothing(shop: Repo, source: str) -> None:
    put_skills(shop)
    check_nothing_happens(shop, source)


def test_a_session_after_clear_is_a_new_one(shop: Repo) -> None:
    put_skills(shop)
    start(shop, "clear")
    assert read_version(shop) == 12


def test_a_helper_or_an_agent_that_an_agent_started_renews_nothing(shop: Repo) -> None:
    put_skills(shop)
    check_nothing_happens(shop, agent_id="h1")
    event = shop.describe("SessionStart", {"session_id": "a1", "source": "startup"})
    done = shop.run(sys.executable, COPY, "hook", stdin=event, env={"CODEX_THREAD_ID": "s1"})
    assert (done.returncode, done.stdout) == (0, "")
    assert read_version(shop) == NOW


@pytest.mark.parametrize("parts", [["home_keeper.py", "keeper"], ["keeper"], ["."]])
@NEEDS_LINKS
def test_a_link_to_another_copy_is_left_alone(shop: Repo, parts: list[str]) -> None:
    """
    As in home-keeper's own project.
    """
    put_skills(shop)
    elsewhere = shop.path.parent / "elsewhere"
    elsewhere.mkdir()
    for part in parts:
        path = shop.path / ".home-keeper" / part
        path.rename(elsewhere / path.name)
        path.symlink_to(elsewhere / path.name)
    check_nothing_happens(shop)


# While something is half done in Git


def make_two_sides(repo: Repo) -> None:
    repo.write("AGENTS.md", "one\n")
    repo.commit()
    repo.git("switch", "-q", "-c", "side")
    repo.write("AGENTS.md", "two\n")
    repo.commit()
    repo.git("switch", "-q", "main")
    repo.write("AGENTS.md", "three\n")
    repo.commit()


@pytest.mark.parametrize("step", ["merge", "rebase", "cherry-pick"])
def test_while_a_merge_or_the_like_is_half_done_it_waits(shop: Repo, step: str) -> None:
    make_two_sides(shop)
    assert shop.run("git", step, "side").returncode != 0
    put_skills(shop)
    check_nothing_happens(shop)
    shop.git(step, "--abort")
    start(shop)
    assert read_version(shop) == 12


def test_a_worktree_renews_its_own_copy_also_while_the_other_one_merges(shop: Repo) -> None:
    make_two_sides(shop)
    shop.git("worktree", "add", "-q", "--detach", "../tree")
    assert shop.run("git", "merge", "side").returncode != 0
    tree = Repo(shop.path.parent / "tree")
    tree.env = shop.env
    put_skills(tree)
    assert "is version 12 now" in start(tree)["person"]
    assert (read_version(tree), read_version(shop)) == (12, NOW)


# When it may not, or can't


def change(repo: Repo, module: str) -> None:
    with (repo.path / f".home-keeper/keeper/{module}").open("a", encoding="utf-8") as file:
        file.write("# mine\n")


def test_a_copy_that_somebody_changed_stays_and_the_person_is_asked_once(shop: Repo) -> None:
    newer = put_skills(shop, 12)
    change(shop, "notes.py")
    told = start(shop)
    assert read_version(shop) == NOW
    assert "# mine" in (shop.path / ".home-keeper/keeper/notes.py").read_text(encoding="utf-8")
    (line,) = told["person"].splitlines()
    assert "version 12 came with the skills. May it take the place of the copy here?" in line
    assert ".home-keeper/keeper/notes.py" in line
    assert str(newer) in told["agent"]
    assert f"renew {shop.path} --replace-changed" in told["agent"]
    assert start(shop) == SILENT


def test_it_asks_again_about_another_change_or_a_newer_version(shop: Repo) -> None:
    put_skills(shop, 12)
    change(shop, "notes.py")
    start(shop)
    change(shop, "paths.py")
    assert "paths.py" in start(shop)["person"]
    assert start(shop) == SILENT
    put_skills(shop, 13)
    assert "version 13" in start(shop)["person"]


def test_the_command_that_the_agent_gets_does_what_it_says(shop: Repo) -> None:
    newer = put_skills(shop, 12)
    change(shop, "notes.py")
    start(shop)
    done = shop.run(sys.executable, str(newer), "renew", str(shop.path), "--replace-changed")
    assert done.returncode == 0, done.stderr
    assert read_version(shop) == 12


def test_a_newer_version_that_does_not_work_here_leaves_the_old_one(shop: Repo) -> None:
    start_file = put_skills(shop, 12)
    (start_file.parent / "keeper/version.py").write_text("half a mod(", encoding="utf-8")
    told = start(shop)
    (line,) = told["person"].splitlines()
    assert "version 12 came with the skills, but the copy here stays as it is:" in line
    assert read_version(shop) == NOW
    assert start(shop) == SILENT
    put_skills(shop, 12)
    assert "is version 12 now" in start(shop)["person"]


def answer_with(repo: Repo, code: str) -> None:
    """
    A newer version that does only this when it is asked to renew the copy.
    """
    put_skills(repo, 12).write_text(f"VERSION = 12\n{code}\n", encoding="utf-8")


def test_a_newer_version_that_breaks_is_no_question(shop: Repo) -> None:
    """
    Python ends with 1 too when a program breaks, so only what it says tells that the person has to say yes.
    """
    answer_with(shop, "raise KeyError('oven')")
    line = start(shop)["person"]
    assert "stays as it is: KeyError: 'oven'" in line
    assert "May it" not in line


def test_a_copy_that_only_the_newer_version_sees_as_a_link_is_left_in_silence(shop: Repo) -> None:
    answer_with(shop, "print('It is a link in Git, so it is no copy.')")
    check_nothing_happens(shop)


@NEEDS_READ_ONLY
def test_a_folder_that_cannot_be_written_leaves_the_old_one(shop: Repo) -> None:
    put_skills(shop, 12)
    start(shop, "resume")  # so that its work folder is there
    home = shop.path / ".home-keeper"
    home.chmod(0o555)
    try:
        line = start(shop)["person"]
    finally:
        home.chmod(0o755)
    assert "stays as it is" in line
    assert read_version(shop) == NOW


def wait_only(repo: Repo, seconds: int) -> None:
    module = repo.path / ".home-keeper/keeper/renew_at_start.py"
    text = module.read_text(encoding="utf-8")
    module.write_text(re.sub(r"^SECONDS = \d+", f"SECONDS = {seconds}", text, flags=re.MULTILINE), encoding="utf-8")


def test_one_that_takes_long_goes_on_alone(shop: Repo) -> None:
    start_file = put_skills(shop, 12)
    start_file.write_text(
        "VERSION = 12\nimport pathlib, sys, time\n"
        "time.sleep(4)\npathlib.Path(sys.argv[2], 'done').touch()\nprint('x')\n",
        encoding="utf-8",
    )
    wait_only(shop, 1)
    began = time.monotonic()
    assert "takes longer than 1 second" in start(shop)["person"]
    assert time.monotonic() - began < 4
    until = time.monotonic() + 20
    while not (shop.path / "done").exists():
        assert time.monotonic() < until
        time.sleep(0.05)


def test_one_that_was_stopped_right_between_two_steps_is_finished(shop: Repo) -> None:
    newer = put_skills(shop, 12)
    assert shop.run(sys.executable, str(newer), "renew", ".").returncode == 0
    waiting = shop.path / ".home-keeper/next"
    waiting.mkdir()
    (shop.path / ".home-keeper/keeper").rename(waiting / "keeper")
    start(shop)
    assert read_version(shop) == 12
    assert not waiting.exists()


def test_two_sessions_at_once_renew_it_once(shop: Repo) -> None:
    put_skills(shop)
    with ThreadPoolExecutor() as pool:
        both = list(pool.map(lambda _: start(shop), range(2)))
    assert read_version(shop) == 12
    assert sorted(bool(told["person"]) for told in both) == [False, True]


# Where the skills are


def install_in_claude(repo: Repo, *versions: int, listed: int | None = None, folder: str = "../home/.claude") -> None:
    """
    The plugin in Claude Code's folder, with each version that is still there, and the one that its list names.
    """
    cache = repo.path / folder / "plugins/cache/home-keeper/home-keeper"
    for version in versions:
        put_skills(repo, version, cache / f"commit{version}/skills")
    if listed:
        entry = {"scope": "user", "installPath": str(cache / f"commit{listed}"), "version": f"commit{listed}"}
        plugins = {"other@home-keeper": [{}], "home-keeper@home-keeper": [entry]}
        text = json.dumps({"version": 2, "plugins": plugins})
        (repo.path / folder / "plugins/installed_plugins.json").write_text(text, encoding="utf-8")


def test_claude_codes_list_decides_and_not_what_is_left_in_its_folder(shop: Repo) -> None:
    install_in_claude(shop, 12, 14, listed=12)
    assert "is version 12 now" in start(shop)["person"]


def test_a_plugin_that_was_removed_from_claude_code_is_left_alone(shop: Repo) -> None:
    install_in_claude(shop, 12)
    check_nothing_happens(shop)


@pytest.mark.parametrize("text", ["", "{", "[]", '{"plugins": 3}', '{"plugins": {"home-keeper@x": [{}]}}'])
def test_a_list_that_cannot_be_read_stops_nothing(shop: Repo, text: str) -> None:
    install_in_claude(shop, 14, listed=14)
    (shop.path / "../home/.claude/plugins/installed_plugins.json").write_text(text, encoding="utf-8")
    check_nothing_happens(shop)
    put_skills(shop, 12)
    assert "is version 12 now" in start(shop)["person"]


@pytest.mark.parametrize(
    "folder",
    [
        ".claude/skills",
        "../home/.claude/skills",
        "../home/.agents/skills",
        "../home/.codex/skills",
        "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills",
    ],
)
def test_every_other_place_with_skills_is_looked_in(shop: Repo, folder: str) -> None:
    put_skills(shop, 12, folder)
    assert "is version 12 now" in start(shop)["person"]


def test_folders_that_were_moved_are_followed(shop: Repo) -> None:
    shop.env.update(CLAUDE_CONFIG_DIR=str(shop.path / "../moved"), CODEX_HOME=str(shop.path / "../codex"))
    install_in_claude(shop, 12, listed=12, folder="../moved")
    assert "is version 12 now" in start(shop)["person"]
    put_skills(shop, 13, "../codex/skills")
    assert "is version 13 now" in start(shop)["person"]
    install_in_claude(shop, 14, listed=14, folder="../third/x")
    shop.env["CLAUDE_CODE_PLUGIN_CACHE_DIR"] = str(shop.path / "../third/x/plugins")
    assert "is version 14 now" in start(shop)["person"]


def test_the_newest_of_all_of_them_counts(shop: Repo) -> None:
    put_skills(shop, 12)
    install_in_claude(shop, 14, listed=14)
    put_skills(shop, 13, "../home/.codex/skills")
    assert "is version 14 now" in start(shop)["person"]


def test_a_copy_that_is_deleted_meanwhile_stays_away_and_nothing_is_said(shop: Repo) -> None:
    start_file = put_skills(shop, 12)
    text = start_file.read_text(encoding="utf-8")
    delete = "import shutil, sys\nshutil.rmtree(sys.argv[2] + '/.home-keeper')\n"
    start_file.write_text(text.replace("HERE =", f"{delete}HERE =", 1), encoding="utf-8")
    assert start(shop) == SILENT
    assert not (shop.path / ".home-keeper").exists()


# How newer versions arrive


def explain(repo: Repo) -> str:
    done = repo.run(sys.executable, COPY, "version")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def set_update(repo: Repo, *, on: bool) -> None:
    text = json.dumps({"home-keeper": {"autoUpdate": True} if on else {}})
    (repo.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")


def test_it_says_when_newer_versions_reach_claude_code_by_themselves(shop: Repo) -> None:
    install_in_claude(shop, 12, listed=12)
    set_update(shop, on=True)
    assert "Newer versions reach Claude Code by themselves" in explain(shop)
    set_update(shop, on=False)
    assert "Newer versions don't reach Claude Code by themselves yet" in (said := explain(shop))
    assert 'then home-keeper, then "Turn on auto-update", and start Claude Code again' in said


@pytest.mark.parametrize("text", [None, "{", "[]", '{"home-keeper": 1}', '{"home-keeper": {"autoUpdate": "x"}}'])
def test_what_it_cannot_read_there_counts_as_off(shop: Repo, text: str | None) -> None:
    install_in_claude(shop, 12, listed=12)
    if text is not None:
        (shop.path / "../home/.claude/plugins/known_marketplaces.json").write_text(text, encoding="utf-8")
    assert "Newer versions don't reach Claude Code by themselves yet" in explain(shop)


def test_it_says_how_they_reach_codex_and_a_folder_with_skills(shop: Repo) -> None:
    assert "ewer" not in explain(shop)
    put_skills(shop, 12, "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills")
    put_skills(shop, 12)
    said = explain(shop)
    assert "Newer versions reach Codex by themselves" in said
    assert f"The skills in {shop.path / IN_THE_PROJECT} get newer only by hand, with: npx skills update" in said
    assert "Claude Code" not in said


@NEEDS_LINKS
def test_skills_that_two_agents_share_are_named_once(shop: Repo) -> None:
    put_skills(shop, 12)
    (shop.path / ".claude").mkdir(exist_ok=True)
    (shop.path / ".claude/skills").symlink_to(shop.path / IN_THE_PROJECT)
    assert explain(shop).count("npx skills update") == 1


# With what else a session starts with


@pytest.fixture
def window(shop: Repo) -> Iterator[Window]:
    shop.configure(handoff={"pick_up": True}, setup={"done": True, "renew_copy": True})
    opened = Window(shop)
    yield opened
    opened.close()


def test_a_handoff_is_still_picked_up_at_the_same_start(window: Window) -> None:
    window.start("s1")
    window.save("Bread", "Bake the bread.")
    put_skills(window.repo)
    told = window.clear("s2")
    assert "Bake the bread." in told.agent
    assert "is version 12 now" in told.agent
    first, second = told.person.splitlines()
    assert "is version 12 now" in first
    assert "Bread" in second


def test_a_handoff_that_fills_the_room_arrives_whole(window: Window) -> None:
    window.start("s1")
    window.save("Bread", f"{'bake ' * 1870}the end")
    put_skills(window.repo)
    told = window.clear("s2")
    assert "the end" in told.agent
    assert len(told.agent.encode()) <= 10_000
    assert "is version 12 now" in told.person


@NEEDS_READ_ONLY
def test_a_pick_up_that_fails_takes_nothing_from_that_line(window: Window) -> None:
    window.start("s1")
    window.save("Bread")
    put_skills(window.repo)
    folder = window.repo.path / ".home-keeper/work/programs"
    folder.chmod(0o555)
    try:
        told = window.clear("s2")
    finally:
        folder.chmod(0o755)
    first, second = told.person.splitlines()
    assert "is version 12 now" in first
    assert "no handoff could be picked up" in second
    assert "is version 12 now" in told.agent
