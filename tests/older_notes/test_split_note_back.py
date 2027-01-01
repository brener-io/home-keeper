"""
Getting a note back that a try-out split into several, when home-keeper is taken out.
"""

from __future__ import annotations

import json
import re
import shlex
from collections.abc import Callable

import pytest
from conftest import Repo
from with_splits import BIG, LABELS, PRICES, SMALL, SPLIT, split, start, write_notes, write_part
from with_try_outs import Tried, commit, edit, keep, keep_well, merge_here, push_from_elsewhere, read, squash_here

CONFIG = ".home-keeper/config.json"
BACK = ("uninstall", "--apply", "--old-notes")
SHOP = "docs/shop.md"
OLD = f"{BIG}\n{SMALL}"
SEPARATE = [
    "These were split off from docs/shop.md. They have its text too, and stay unless the person wants them gone:",
    f"  - {PRICES}",
    f"  - {LABELS}",
]
TWO = f"{PRICES} and {LABELS}"


def make(project: Repo, *steps: dict[str, object]) -> Tried:
    """
    A try-out in which nothing is done yet. Without steps, its plan has the split and a fix.
    """
    write_notes(project)
    there = start(project, *(steps or (SPLIT, {"note": "README.md", "do": "fix"})))
    return Tried(project, there, there.path.name.rpartition("-try-out-")[2])


@pytest.fixture
def tried(bare_repo: Repo) -> Tried:
    made = make(bare_repo)
    split(made.there, {PRICES: BIG, LABELS: SMALL})
    edit(made.there, "README.md", "# Bakery", "# The bakery", "2: Name it")
    return made


def run(repo: Repo, *args: str) -> str:
    done = repo.apart(*args)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def refuse(repo: Repo, *args: str) -> str:
    before = list_notes(repo)
    done = repo.apart(*args)
    assert done.returncode == 2
    assert list_notes(repo) == before
    return done.stderr


def list_notes(repo: Repo) -> dict[str, str]:
    found = (path for path in repo.path.rglob("*.md") if path.is_file() and ".git" not in path.parts)
    return {path.relative_to(repo.path).as_posix(): path.read_text(encoding="utf-8") for path in found}


def take_in(one: Tried, go_in: Callable[[Tried], None] = merge_here, *more: str) -> Repo:
    """
    Keep it and take its folder away, with the plan in it. Gives the person's own folder.
    """
    keep_well(one, "--apply", *more)
    go_in(one)
    run(one.mine, "try-out", "remove", "--apply")
    return one.mine


def read_last_command(said: str) -> list[str]:
    """
    What it gives for taking the new notes away too.
    """
    return shlex.split(re.findall(r"^Without .+: home_keeper\.py (.+)$", said, re.MULTILINE)[0])


@pytest.mark.parametrize("go_in", [merge_here, squash_here])
def test_the_old_note_comes_back_whole_and_its_new_ones_stay(tried: Tried, go_in: Callable[[Tried], None]) -> None:
    before = list_notes(tried.mine)
    assert before[SHOP] == OLD
    mine = take_in(tried, go_in)
    said = run(mine, "uninstall")
    assert f"  - {SHOP}, which was split into {TWO}\n" in said
    assert "\n".join(SEPARATE) in said
    run(mine, *BACK)
    assert list_notes(mine) == {**before, PRICES: BIG, LABELS: SMALL}


@pytest.mark.parametrize("in_one_go", [False, True])
def test_the_new_notes_go_too_after_a_yes_to_that(tried: Tried, *, in_one_go: bool) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    if not in_one_go:
        run(mine, *BACK)
        assert SHOP not in run(mine, "uninstall").split("These were split off")[0]
    command = read_last_command(run(mine, "uninstall"))
    assert command == [*BACK, PRICES, LABELS]
    run(mine, *command)
    assert list_notes(mine) == before
    run(mine, *command)  # the same command can run twice
    assert list_notes(mine) == before


def test_one_of_the_new_notes_can_go_and_a_link_to_it_is_named(tried: Tried) -> None:
    mine = take_in(tried)
    edit(mine, PRICES, "# prices", "# prices\n\nSee labels.md.")
    said = run(mine, *BACK, LABELS)
    assert f"  - {PRICES} links to {LABELS}, which goes\n" in said
    after = list_notes(mine)
    assert PRICES in after
    assert LABELS not in after


def test_the_command_that_shows_a_change_works_in_every_folder(tried: Tried) -> None:
    mine = take_in(tried)
    edit(mine, LABELS, "Rule 3 about labels", "Rule 3 costs 12 and")
    (shown,) = re.findall(r"changed since: (git diff .+)$", run(mine, "uninstall"), re.MULTILINE)
    for folder in (mine.path, mine.path / "docs", mine.path / "docs/shop"):
        done = mine.at(folder).run(*shlex.split(shown))
        assert "+Rule 3 costs 12 and" in done.stdout, (folder, done.stderr)


def test_a_new_note_that_changed_since_is_named_with_its_change(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    edit(mine, LABELS, "Rule 3 about labels", "Rule 3 costs 12 and")
    said = run(mine, "uninstall")
    (shown,) = re.findall(rf"^  - {LABELS}\n      changed since: (git diff .+)$", said, re.MULTILINE)
    changed = mine.run_line(shown).stdout
    assert "-Rule 3 about labels is useful here.\n+Rule 3 costs 12 and is useful here.\n" in changed
    run(mine, *BACK)
    assert "Rule 3 costs 12" in list_notes(mine)[LABELS]
    run(mine, *BACK, PRICES, LABELS)
    assert list_notes(mine) == before


def test_a_change_in_a_new_note_that_is_not_committed_is_never_lost(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write(LABELS, "# Labels\n\nQuite another way.\n")
    said = run(mine, "uninstall")
    assert f"      First commit {LABELS}, or put it somewhere else" in said
    assert read_last_command(said) == [*BACK, PRICES]
    assert f"{LABELS} would be lost" in refuse(mine, *BACK, PRICES, LABELS)


def change_elsewhere(tried: Tried, path: str, old: str, new: str) -> str:
    """
    Somebody else changes a note during the try-out, and the person pulls that. Gives the commit.
    """
    push_from_elsewhere(tried, path, old, new)
    tried.mine.git("merge", "-q", "--no-edit", "origin/main")
    return read(tried.mine, "rev-parse", "origin/main")


@pytest.mark.parametrize("go_in", [merge_here, squash_here])
def test_a_change_of_somebody_else_to_the_old_note_is_shown_and_makes_it_a_choice(
    tried: Tried, go_in: Callable[[Tried], None]
) -> None:
    first = read(tried.mine, "rev-parse", "HEAD")
    theirs = change_elsewhere(tried, SHOP, "Rule 7 about prices", "Rule 7 costs 12 and")
    if keep(tried, "--apply").returncode:  # Git can't always tell where that text is now
        tried.there.git("rm", "-q", "--ignore-unmatch", SHOP)
        tried.there.write(PRICES, BIG)
        commit(tried.there, "As the try-out has it")
    mine = take_in(tried, go_in)
    said = run(mine, "uninstall")
    assert (
        f"  - {SHOP}\n      then: git show {first[:12]}:{SHOP}\n"
        f"      during the try-out: git show {theirs[:12]}:{SHOP}\n      now:  {TWO}, split off from it\n"
    ) in said
    assert "Rule 7 costs 12" in mine.run_line(f"git show {theirs[:12]}:{SHOP}").stdout
    run(mine, *BACK)
    assert SHOP not in list_notes(mine)
    assert f"{SHOP} doesn't come back" in refuse(mine, *BACK, PRICES)
    command = read_last_command(said)
    assert command == [*BACK, SHOP, PRICES, LABELS]
    run(mine, *command)
    after = list_notes(mine)
    assert after[SHOP] == OLD
    assert not {PRICES, LABELS} & after.keys()


def test_a_new_note_that_somebody_else_made_too_is_shown_as_well(tried: Tried) -> None:
    theirs = change_elsewhere(tried, "AGENTS.md", "# Rules", "# The rules")
    there = tried.mine.at(tried.mine.path.parent / "theirs")
    there.write(LABELS, "# Labels\n\nOne costs 12.\n")
    commit(there, "What a label costs")
    there.git("push", "-q", "origin", "main")
    tried.mine.git("pull", "-q", "--ff-only", "origin", "main")
    theirs = read(there, "rev-parse", "HEAD")
    assert keep(tried, "--apply").returncode == 1
    tried.there.git("checkout", "--ours", "--", LABELS)
    commit(tried.there, "As the try-out has it")
    said = run(take_in(tried), "uninstall")
    assert f"  - {LABELS}\n      during the try-out: git show {theirs[:12]}:{LABELS}\n" in said


def test_without_some_of_its_numbers_it_comes_back_too(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried, merge_here, "--except", "2")
    run(mine, *BACK, PRICES, LABELS)
    assert list_notes(mine) == before


@pytest.mark.parametrize("is_late", [False, True])
def test_a_split_that_was_left_out_leaves_nothing_to_choose(tried: Tried, *, is_late: bool) -> None:
    before = list_notes(tried.mine)
    if is_late:  # after it was written down
        keep_well(tried, "--apply")
    mine = take_in(tried, merge_here, "--except", "1")
    assert "split off" not in run(mine, "uninstall")
    run(mine, *BACK)
    assert list_notes(mine) == before


@pytest.mark.parametrize("path", [SHOP, "docs/how.md"])
def test_a_new_note_in_the_place_of_an_old_one_is_shown_first_and_goes_only_by_name(bare_repo: Repo, path: str) -> None:
    """
    Of the note that was split itself, and of another one that made room for it.
    """
    other = "docs/labels.md"  # the new ones are in one folder
    moves: dict[str, object] = {"note": "docs/how.md", "do": "move", "to": "docs/ovens.md"}
    tried = make(bare_repo, moves, {**SPLIT, "to": [path, other]})
    before = list_notes(tried.mine)
    first = read(tried.mine, "rev-parse", "HEAD")
    tried.there.git("mv", "docs/how.md", "docs/ovens.md")
    commit(tried.there, "1: Name it after what is in it")
    split(tried.there, {path: BIG, other: SMALL}, "2: Split the note about the shop")
    mine = take_in(tried)
    said = run(mine, "uninstall")
    assert f"  - {path}\n      then: git show {first[:12]}:{path}\n      now:  {path}" in said
    run(mine, *BACK)
    assert list_notes(mine)[path] == BIG
    run(mine, *BACK, path, other)
    assert list_notes(mine) == before


HOW, OVENS, NEXT_TO_IT = "docs/how.md", "docs/ovens.md", "docs/labels.md"
SINCE = "# Shop\n\nWe sell bread.\n"


def take_in_with_a_note_in_the_place_of_another(project: Repo) -> tuple[dict[str, str], Repo]:
    """
    One note moved, and a new note of a split has its place. Since then somebody wrote another note about the shop.
    Gives the notes from before all that, too.
    """
    tried = make(project, {"note": HOW, "do": "move", "to": OVENS}, {**SPLIT, "to": [HOW, NEXT_TO_IT]})
    before = list_notes(tried.mine)
    tried.there.git("mv", HOW, OVENS)
    commit(tried.there, "1: Name it after what is in it")
    split(tried.there, {HOW: BIG, NEXT_TO_IT: SMALL}, "2: Split the note about the shop")
    mine = take_in(tried)
    mine.write(SHOP, SINCE)
    commit(mine, "A new page about the shop")
    return before, mine


def test_without_the_plan_each_new_note_is_named_as_one_that_goes_however_long_the_list_is(bare_repo: Repo) -> None:
    """
    Nothing remembers then that it was a split, and the new notes go with the yes to the old ones.
    """
    moves = {f"docs/a/{number}.md": f"docs/b/{number}.md" for number in range(30)}
    for path in moves:
        bare_repo.write(path, write_part(path, 30))
    tried = make(bare_repo, SPLIT, *(dict[str, object](note=path, do="move", to=to) for path, to in moves.items()))
    before = list_notes(tried.mine)
    split(tried.there, {PRICES: BIG, LABELS: SMALL})
    (tried.there.path / "docs/b").mkdir()
    for path, to in moves.items():
        tried.there.git("mv", path, to)
    commit(tried.there, "2: Put the cakes in one folder")
    (tried.there.path / ".home-keeper/work/try-out/plan.json").unlink()
    mine = take_in(tried)
    said = run(mine, "uninstall")
    assert "more. To see all of them: home_keeper.py uninstall --all" in said
    named = [line for line in said.splitlines() if line.startswith("  - ") and line.endswith((" goes", "made it"))]
    going = [path for path in list_notes(mine) if path not in before]
    assert {PRICES, LABELS} <= {*going}
    assert [path for path in going if sum(f" {path} goes" in line for line in named) != 1] == []
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_an_old_note_never_goes_over_a_new_one_of_a_split_that_stays_split(bare_repo: Repo) -> None:
    """
    Or the text of that split would be nowhere.
    """
    before, mine = take_in_with_a_note_in_the_place_of_another(bare_repo)
    said = refuse(mine, *BACK, HOW)
    assert f"{HOW} can't come back, because what has its place now has text of an old note: {SHOP} doesn't" in said
    said = run(mine, "uninstall")
    assert f"      only together with {SHOP}, because what has its place has text of that\n" in said
    (shown,) = re.findall(r"^With the old one of a note that changed: home_keeper\.py (.+)$", said, re.MULTILINE)
    assert shlex.split(shown) == [*BACK, SHOP, HOW]
    run(mine, *shlex.split(shown))
    assert list_notes(mine) == {**before, NEXT_TO_IT: SMALL}


def test_a_new_note_that_a_disk_takes_for_an_old_one_that_moved_is_not_written_over(bare_repo: Repo) -> None:
    """
    Many disks have room for only one of docs/how.md and docs/How.md. Nobody named it, so it has to stay.
    """
    capital = "docs/How.md"
    tried = make(bare_repo, {"note": HOW, "do": "move", "to": OVENS}, {**SPLIT, "to": [capital, NEXT_TO_IT]})
    tried.there.git("mv", HOW, OVENS)
    commit(tried.there, "1: Name it after what is in it")
    split(tried.there, {capital: BIG, NEXT_TO_IT: SMALL}, "2: Split the note about the shop")
    mine = take_in(tried)
    mine.write(SHOP, SINCE)
    commit(mine, "A new page about the shop")
    has_room_for_both = not (mine.path / HOW).exists()
    run(mine, *BACK)
    assert list_notes(mine)[capital] == BIG
    if not has_room_for_both:
        assert HOW in refuse(mine, *BACK, HOW)
        run(mine, *BACK, HOW, SHOP)
        after = list_notes(mine)
        assert (after[SHOP], after[HOW]) == (OLD, write_part("ovens", 30))
        assert capital not in after


def test_an_old_note_that_can_not_come_back_keeps_out_the_one_whose_place_its_new_note_has(bare_repo: Repo) -> None:
    _, mine = take_in_with_a_note_in_the_place_of_another(bare_repo)
    (mine.path / SHOP).unlink()
    mine.write(f"{SHOP}/today.txt", "We are open.\n")
    commit(mine, "A folder instead")
    said = run(mine, "uninstall")
    closed = f"{SHOP} can't come back: {SHOP} is a folder now"
    assert f"  - {HOW} can't come back, because what has its place has text of {SHOP}. {closed}\n" in said
    assert "--old-notes docs" not in said
    assert closed in refuse(mine, *BACK, HOW)


def test_notes_that_were_split_into_each_others_places_come_back_together(bare_repo: Repo) -> None:
    """
    And never one of the two without the other.
    """
    days, hours = "docs/how/days.md", "docs/how/hours.md"
    tried = make(bare_repo, {**SPLIT, "to": [HOW, NEXT_TO_IT]}, {"note": HOW, "do": "split", "to": [days, hours]})
    before = list_notes(tried.mine)
    for path, text in {days: write_part("ovens", 15), hours: write_part("ovens", 30)}.items():
        tried.there.write(path, text)
    tried.there.git("rm", "-q", HOW)
    commit(tried.there, "2: Split the note about the ovens")
    split(tried.there, {HOW: BIG, NEXT_TO_IT: SMALL})
    mine = take_in(tried)
    mine.write(SHOP, SINCE)
    commit(mine, "A new page about the shop")
    assert f"{HOW} can't come back" in refuse(mine, *BACK, HOW, days, hours)
    assert f"{HOW} doesn't come back unless it is named too" in refuse(mine, *BACK, days)
    command = read_last_command(run(mine, "uninstall"))
    assert command == [*BACK, SHOP, HOW, days, hours, NEXT_TO_IT]
    run(mine, *command)
    assert list_notes(mine) == before


def test_no_command_names_an_old_note_that_waits_for_work_to_be_committed(bare_repo: Repo) -> None:
    _, mine = take_in_with_a_note_in_the_place_of_another(bare_repo)
    mine.write(SHOP, f"{SINCE}And cake.\n")
    said = run(mine, "uninstall")
    assert f"      First commit {SHOP}, or put it somewhere else" in said
    assert not [line for line in said.splitlines() if "--old-notes" in line and HOW in line]
    assert f"{SHOP} would be lost" in refuse(mine, *BACK, SHOP, HOW)


def test_a_new_note_that_differs_only_in_capitals_goes_only_by_name_and_in_one_go(bare_repo: Repo) -> None:
    """
    Many disks have room for only one of the two.
    """
    capital, other = "docs/Shop.md", "docs/labels.md"
    tried = make(bare_repo, {**SPLIT, "to": [capital, other]})
    before = list_notes(tried.mine)
    split(tried.there, {capital: BIG, other: SMALL})
    mine = take_in(tried)
    said = run(mine, "uninstall")
    run(mine, *BACK)
    assert list_notes(mine)[capital] == BIG
    run(mine, *read_last_command(said))
    assert list_notes(mine) == before


def take_in_with_the_old_note_beside_its_new_ones(project: Repo) -> Repo:
    """
    With this version such a split isn't done, so it isn't kept. An older one kept it.
    """
    tried = make(project, SPLIT)
    tried.there.write(PRICES, BIG)
    tried.there.write(LABELS, SMALL)
    commit(tried.there, "1: Split the note about the shop")
    (plan,) = tried.there.path.rglob("plan.json")
    plan.unlink()
    keep_well(tried, "--apply")
    settings = json.loads((tried.there.path / CONFIG).read_text(encoding="utf-8"))
    settings["try_out"]["split"] = {SHOP: [PRICES, LABELS]}
    tried.there.write(CONFIG, json.dumps(settings))
    commit(tried.there, "Remember the split")
    return take_in(tried)


def test_the_new_notes_stay_when_the_old_one_stayed_too_but_has_another_text_by_now(bare_repo: Repo) -> None:
    mine = take_in_with_the_old_note_beside_its_new_ones(bare_repo)
    mine.write(SHOP, SINCE)
    commit(mine, "A new page about the shop")
    assert f"{SHOP} doesn't come back unless it is named too" in refuse(mine, *BACK, PRICES, LABELS)
    command = read_last_command(run(mine, "uninstall"))
    assert command == [*BACK, SHOP, PRICES, LABELS]
    run(mine, *command)
    after = list_notes(mine)
    assert after[SHOP] == OLD
    assert not {PRICES, LABELS} & after.keys()


def test_an_old_note_that_stayed_beside_its_new_ones_leaves_those_to_the_person(bare_repo: Repo) -> None:
    mine = take_in_with_the_old_note_beside_its_new_ones(bare_repo)
    said = run(mine, *BACK)
    assert "\n".join(SEPARATE) in said
    after = list_notes(mine)
    assert {SHOP, PRICES, LABELS} <= after.keys()
    run(mine, *BACK, PRICES, LABELS)
    assert list_notes(mine) == {path: text for path, text in after.items() if path not in (PRICES, LABELS)}


def test_it_works_on_another_computer_and_says_so_when_git_has_no_earlier_text(tried: Tried) -> None:
    """
    One new commit has no trace of how the clean-up itself left a note that the person's own work changed.
    """
    before = list_notes(tried.mine)
    change_elsewhere(tried, "AGENTS.md", "# Rules", "# The rules")
    before["AGENTS.md"] = before["AGENTS.md"].replace("# Rules", "# The rules")
    keep_well(tried, "--apply")
    settings = json.loads((tried.there.path / CONFIG).read_text(encoding="utf-8"))
    assert settings["try_out"]["split"] == {SHOP: [PRICES, LABELS]}
    settings["try_out"]["notes"][LABELS] = "1" * 40
    tried.there.write(CONFIG, json.dumps(settings))
    squash_here(tried)
    tried.mine.write(CONFIG, json.dumps(settings))
    commit(tried.mine, "Another text then")
    there = tried.mine.at(tried.mine.path.parent / "clone")
    tried.mine.git("clone", "-q", "--no-local", str(tried.mine.path), str(there.path))
    said = run(there, "uninstall")
    assert f"  - {LABELS}\n      changed since. Git doesn't have how it was here. Now: {LABELS}\n" in said
    run(there, *BACK, PRICES, LABELS)
    assert {path: text for path, text in list_notes(there).items() if path != "AGENTS.md"} == {
        path: text for path, text in before.items() if path != "AGENTS.md"
    }


def test_the_record_of_an_older_version_works_as_before(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    settings = json.loads((mine.path / CONFIG).read_text(encoding="utf-8"))
    del settings["try_out"]["split"]
    settings["try_out"]["moved"] = {PRICES: SHOP}
    mine.write(CONFIG, json.dumps(settings))
    said = run(mine, "uninstall")
    assert f"  - {SHOP}, and {PRICES} goes\n" in said
    assert f"  - {LABELS} goes, because the clean-up made it\n" in said
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_without_a_split_the_record_is_as_an_older_version_knows_it(bare_repo: Repo) -> None:
    tried = make(bare_repo, {"note": "README.md", "do": "fix"})
    edit(tried.there, "README.md", "# Bakery", "# The bakery", "1: Name it")
    keep_well(tried, "--apply")
    settings = json.loads((tried.there.path / CONFIG).read_text(encoding="utf-8"))
    assert set(settings["try_out"]) == {"starting_commit", "notes", "moved"}
    assert "ready to go into main" in keep_well(tried)


def test_a_split_that_leads_elsewhere_or_is_damaged_brings_nothing_back(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write("../outside.md", "Of somebody else.\n")
    settings = json.loads((mine.path / CONFIG).read_text(encoding="utf-8"))
    wrong = [
        {SHOP: PRICES},
        {SHOP: [3]},
        {SHOP: []},
        {SHOP: ["../outside.md"]},
        {"../outside.md": [PRICES]},
        {SHOP: [PRICES, PRICES]},
        {SHOP: ["docs/nothing.md"]},
        {SHOP: [PRICES], "README.md": [PRICES]},
    ]
    for one in wrong:
        mine.write(CONFIG, json.dumps({**settings, "try_out": {**settings["try_out"], "split": one}}))
        assert "remembers of the try-out is damaged.\n" in run(mine, "uninstall"), one
    assert (mine.path.parent / "outside.md").exists()


def test_a_correction_after_it_was_written_down_keeps_the_split(tried: Tried) -> None:
    keep_well(tried, "--apply")
    edit(tried.there, LABELS, "Rule 3 about labels", "Rule 3 about the labels", "Put right what the check found")
    (plan,) = tried.there.path.rglob("plan.json")
    plan.unlink()
    mine = take_in(tried)
    said = run(mine, "uninstall")
    assert "\n".join(SEPARATE) in said
    assert "changed since" not in said


def test_a_large_new_note_is_never_taken_for_the_old_one_that_moved(bare_repo: Repo) -> None:
    """
    Nearly all of the text is in one of them, so Git would call that a move.
    """
    tried = make(bare_repo, SPLIT)
    small = write_part("labels", 1)
    split(tried.there, {PRICES: OLD, LABELS: small})
    mine = take_in(tried)
    run(mine, *BACK)
    after = list_notes(mine)
    assert (after[SHOP], after[PRICES], after[LABELS]) == (OLD, OLD, small)


def test_a_change_since_to_a_new_note_in_the_place_of_an_old_one_is_named(bare_repo: Repo) -> None:
    """
    Or a yes to the old note goes over it, and nobody heard of it. Also when it kept the name of the split note.
    """
    for number, path in enumerate((HOW, SHOP)):
        mine = bare_repo.at(bare_repo.path / f"{number}")
        mine.path.mkdir()
        mine.git("init", "-q", "-b", "main")
        moves: list[dict[str, object]] = [{"note": HOW, "do": "move", "to": OVENS}] if path == HOW else []
        tried = make(mine, *moves, {**SPLIT, "to": [path, NEXT_TO_IT]})
        if moves:
            tried.there.git("mv", HOW, OVENS)
            commit(tried.there, "1: Name it after what is in it")
        split(tried.there, {path: BIG, NEXT_TO_IT: SMALL}, f"{len(moves) + 1}: Split the note about the shop")
        take_in(tried)
        assert "changed since" not in run(mine, "uninstall")
        edit(mine, path, "Rule 7 about prices", "Rule 7 costs 12 and")
        said = run(mine, "uninstall")
        (shown,) = re.findall(rf"^      now:  {path}.*\n      changed since: (git diff .+)$", said, re.MULTILINE)
        assert "+Rule 7 costs 12 and is useful here.\n" in mine.run_line(shown).stdout


TRIPS = "docs/trips.md"
DELIVERY, VANS = write_part("delivery", 20), write_part("vans", 20)
SHORTEN: dict[str, object] = {"note": TRIPS, "do": "shorten", "words": 145, "to": [LABELS]}
JOIN: dict[str, object] = {"note": TRIPS, "do": "join", "to": LABELS}


def take_in_with_text_of_another_note(project: Repo, step: dict[str, object]) -> Repo:
    """
    A new note of the split also got text of a note about something else.
    """
    project.write(TRIPS, f"# Trips\n\n{DELIVERY}{VANS}")
    tried = make(project, SPLIT, step)
    split(tried.there, {PRICES: BIG, LABELS: SMALL})
    if step["do"] == "join":
        tried.there.git("rm", "-q", TRIPS)
        tried.there.write(LABELS, f"{SMALL}\n{DELIVERY}{VANS}")
    else:
        tried.there.write(TRIPS, f"# Trips\n\n{VANS}")
        tried.there.write(LABELS, f"{SMALL}\n{DELIVERY}")
    commit(tried.there, "2: Put the delivery where it belongs")
    return take_in(tried)


def test_a_new_note_with_text_of_another_old_note_goes_only_once_that_is_back_too(bare_repo: Repo) -> None:
    """
    That one changed since, so it doesn't come back by itself, and then its text would be nowhere.
    """
    mine = take_in_with_text_of_another_note(bare_repo, SHORTEN)
    edit(mine, TRIPS, "Rule 3 about vans", "Rule 3 costs 12 and")
    said = run(mine, "uninstall")
    assert f"  - {LABELS}\n      has text of {TRIPS} too, so it goes only when that comes back\n" in said
    assert f"{LABELS} can't go, because it has text of an old note: {TRIPS} doesn't" in refuse(mine, *BACK, LABELS)
    command = read_last_command(said)
    assert command == [*BACK, TRIPS, PRICES, LABELS]
    run(mine, *BACK, PRICES)  # which has none of it
    assert DELIVERY in list_notes(mine)[LABELS]
    run(mine, *command)
    after = list_notes(mine)
    assert after[TRIPS] == f"# Trips\n\n{DELIVERY}{VANS}"
    assert not {PRICES, LABELS} & after.keys()


def test_a_note_that_was_joined_into_a_new_one_and_is_there_again_keeps_that_one(bare_repo: Repo) -> None:
    mine = take_in_with_text_of_another_note(bare_repo, JOIN)
    mine.write(TRIPS, "# Trips\n\nOnly on Monday.\n")
    commit(mine, "A new page about trips")
    assert f"{TRIPS} doesn't come back unless it is named too" in refuse(mine, *BACK, PRICES, LABELS)
    assert read_last_command(run(mine, "uninstall")) == [*BACK, TRIPS, PRICES, LABELS]


@pytest.mark.parametrize("step", [SHORTEN, JOIN])
def test_a_new_note_with_text_of_another_one_that_comes_back_by_itself_can_go(
    bare_repo: Repo, step: dict[str, object]
) -> None:
    mine = take_in_with_text_of_another_note(bare_repo, step)
    said = run(mine, "uninstall")
    assert "has text of" not in said
    assert read_last_command(said) == [*BACK, PRICES, LABELS]
    run(mine, *BACK, PRICES, LABELS)
    assert {path for path in list_notes(mine) if path.startswith("docs/")} == {SHOP, HOW, TRIPS}


def test_an_old_note_goes_over_a_new_one_with_text_of_another_only_together_with_that(bare_repo: Repo) -> None:
    bare_repo.write(TRIPS, f"# Trips\n\n{DELIVERY}{VANS}")
    tried = make(
        bare_repo,
        {"note": HOW, "do": "move", "to": OVENS},
        {**SPLIT, "to": [HOW, NEXT_TO_IT]},
        {**SHORTEN, "to": [HOW]},
    )
    tried.there.git("mv", HOW, OVENS)
    commit(tried.there, "1: Name it after what is in it")
    split(tried.there, {HOW: BIG, NEXT_TO_IT: SMALL}, "2: Split the note about the shop")
    tried.there.write(TRIPS, f"# Trips\n\n{VANS}")
    tried.there.write(HOW, f"{BIG}\n{DELIVERY}")
    commit(tried.there, "3: Put the delivery where it belongs")
    mine = take_in(tried)
    edit(mine, TRIPS, "Rule 3 about vans", "Rule 3 costs 12 and")
    said = run(mine, "uninstall")
    assert f"      only together with {TRIPS}, because what has its place has text of that\n" in said
    assert f"{TRIPS} doesn't come back unless it is named too" in refuse(mine, *BACK, HOW)
    run(mine, *BACK, HOW, TRIPS)
    after = list_notes(mine)
    assert (after[HOW], after[TRIPS]) == (write_part("ovens", 30), f"# Trips\n\n{DELIVERY}{VANS}")
