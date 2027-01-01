"""
Getting the notes from before a kept try-out back, when home-keeper is taken out.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES, NEEDS_LINKS, NEEDS_ONE_SPELLING, NEEDS_READ_ONLY
from with_try_outs import (
    HOW,
    PLAN,
    Tried,
    commit,
    edit,
    find_folder,
    keep,
    keep_well,
    merge_here,
    push_from_elsewhere,
    read,
    squash_here,
)

CONFIG = ".home-keeper/config.json"
BACK = ("uninstall", "--apply", "--old-notes")
KEEP_OUT = "Only write down what this project needs."
CHANGED = "# How\n\nQuite another way.\n"


def run(repo: Repo, *args: str) -> str:
    done = repo.apart(*args)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def refuse(repo: Repo, *args: str) -> str:
    done = repo.apart(*args)
    assert done.returncode == 2
    return done.stderr


def list_notes(repo: Repo) -> dict[str, bytes]:
    """
    Every note on disk, by its name as the disk has it.
    """
    found = (path for path in repo.path.rglob("*.md") if ".git" not in path.parts and path.is_file())
    return {path.relative_to(repo.path).as_posix(): path.read_bytes() for path in found}


def take_in(one: Tried, go_in: Callable[[Tried], None] = merge_here) -> Repo:
    """
    Keep all of it, and finish the setup as the skill does. Gives the person's own folder.
    """
    keep_well(one, "--apply")
    go_in(one)
    run(one.mine, "try-out", "remove", "--apply")
    run(one.mine, "install", ".")
    settings = json.loads((one.mine.path / CONFIG).read_text(encoding="utf-8"))
    one.mine.write(CONFIG, json.dumps({**settings, "setup": {"done": True}}))
    commit(one.mine, "Switch home-keeper on")
    return one.mine


def is_out(repo: Repo) -> bool:
    return not (repo.path / ".home-keeper").exists()


# All of them


@pytest.mark.parametrize("go_in", [merge_here, squash_here])
def test_every_note_comes_back_as_it_was(tried: Tried, go_in: Callable[[Tried], None]) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried, go_in)
    head = read(mine, "rev-parse", "HEAD")
    run(mine, *BACK)
    assert list_notes(mine) == before
    assert is_out(mine)
    assert read(mine, "rev-parse", "HEAD") == head
    assert read(mine, "diff", "--cached", "--name-only") == ""


def test_the_plan_names_them_and_changes_nothing(tried: Tried) -> None:
    mine = take_in(tried)
    for more in ((), ("--old-notes",)):
        said = run(mine, "uninstall", *more)
        assert "  - PLAN.md, and docs/plan.md goes\n" in said
        assert "  - docs/how.md, as it was then\n" in said
        assert "  - docs/old.md, which the clean-up took away\n" in said
        assert "home_keeper.py uninstall --apply --old-notes\n" in said
    assert read(mine, "status", "--short") == ""


def test_the_yes_to_taking_it_out_leaves_them_alone_and_they_can_come_later(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    said = run(mine, "uninstall", "--apply")
    assert is_out(mine)
    assert set(list_notes(mine)) == {"AGENTS.md", "docs/how.md", "docs/index.md", "docs/plan.md"}
    assert "Until this is committed, they can still come back: home_keeper.py uninstall --apply --old-notes" in said
    run(mine, *BACK)
    assert list_notes(mine) == before
    commit(mine, "Take home-keeper out")
    assert "old note" not in run(mine, "uninstall")


def test_without_a_try_out_it_says_nothing_about_them(shop: Repo) -> None:
    assert "old note" not in run(shop, "uninstall").lower()
    assert "There are no old notes to put back here" in run(shop, *BACK)
    assert is_out(shop)


def test_a_correction_that_came_after_the_newest_work_goes_with_the_clean_up(tried: Tried) -> None:
    tried.mine.write("docs/how.md", HOW.replace("Way 2 goes", "Way 2 now goes"))
    commit(tried.mine, "My own work")
    before = list_notes(tried.mine)
    keep_well(tried, "--apply")
    tried.there.write("docs/plan.md", PLAN + "The rest is in more.md.\n")
    tried.there.write("docs/more.md", "# More\n\nA hinge.\n")
    commit(tried.there, "Put right what the check found")
    mine = take_in(tried)
    said = run(mine, *BACK)
    after = list_notes(mine)
    how = after.pop("docs/how.md")
    assert how == HOW.replace("Way 2 goes", "Way 2 now goes").replace("Way 19 goes like this.\n", "").encode()
    assert "  - docs/how.md\n      then: git show " in said  # both sides changed it, so the person chooses
    assert after == {path: text for path, text in before.items() if path != "docs/how.md"}


# A note that changed since


def test_one_that_changed_stays_and_both_versions_are_shown(tried: Tried) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    mine = take_in(tried)
    mine.write("docs/how.md", CHANGED)
    commit(mine, "Another way")
    said = run(mine, "uninstall")
    then = f"git show {start[:12]}:docs/how.md"
    assert f"  - docs/how.md\n      then: {then}\n      now:  docs/how.md\n" in said
    assert mine.run_line(then).stdout == HOW
    run(mine, *BACK)
    after = list_notes(mine)
    assert after["docs/how.md"] == CHANGED.encode()
    assert after["PLAN.md"] == PLAN.encode()


def test_one_that_changed_comes_back_once_the_person_names_it(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    mine.write("docs/how.md", CHANGED)
    mine.write("docs/plan.md", PLAN + "One more step.\n")
    commit(mine, "Another way, and one more step")
    run(mine, *BACK, "docs/how.md", "docs/plan.md")
    assert list_notes(mine) == before


def test_a_change_that_is_not_committed_is_never_lost(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write("docs/how.md", CHANGED)
    assert "      First commit docs/how.md, or put it somewhere else" in run(mine, "uninstall")
    said = refuse(mine, *BACK, "docs/how.md")
    assert "docs/how.md would be lost" in said
    assert "Nothing was changed" in said
    assert read(mine, "status", "--short") == "M docs/how.md"


def test_one_that_moved_and_was_deleted_since_is_a_choice_too(tried: Tried) -> None:
    mine = take_in(tried)
    mine.git("rm", "-q", "docs/plan.md")
    commit(mine, "The plan is done")
    assert "      now:  it isn't there any more\n" in run(mine, "uninstall")
    assert "PLAN.md" not in list_notes(mine)
    run(mine, *BACK, "PLAN.md")
    assert list_notes(mine)["PLAN.md"] == PLAN.encode()


def test_a_name_that_is_no_old_note_stops_it_before_anything_changes(tried: Tried) -> None:
    mine = take_in(tried)
    assert "docs/nothing.md is no old note" in refuse(mine, *BACK, "docs/nothing.md")
    assert read(mine, "status", "--short") == ""


def test_an_empty_name_is_refused_and_not_taken_for_a_note_that_went(tried: Tried) -> None:
    mine = take_in(tried)
    assert "an empty name is no old note" in refuse(mine, *BACK, "")
    mine.write("docs/old.md", CHANGED)
    commit(mine, "Another old one")
    assert "an empty name is no old note" in refuse(mine, *BACK, "docs/how.md", "")
    assert read(mine, "status", "--short") == ""


# A note that somebody else changed during the try-out


def change_elsewhere(tried: Tried, path: str, old: str, new: str) -> str:
    """
    Somebody else changes a note, and the person pulls that. Gives the commit.
    """
    push_from_elsewhere(tried, path, old, new)
    tried.mine.git("merge", "-q", "--no-edit", "origin/main")
    return read(tried.mine, "rev-parse", "origin/main")


def keep_as_the_clean_up_has_it(tried: Tried, path: str, *more: str) -> None:
    """
    Git can't join what both changed, and the person chooses the side of the try-out.
    """
    done = keep(tried, "--apply", *more)
    assert done.returncode == 1, done.stderr
    assert f"  - {path}\n      the try-out: " in done.stdout
    if tried.there.run("git", "cat-file", "-e", f"HEAD:{path}").returncode == 0:
        tried.there.git("checkout", "--ours", "--", path)
        tried.there.git("add", path)
    else:
        tried.there.git("rm", "-q", path)
    tried.there.git("commit", "-q", "--no-verify", "--no-edit")


@pytest.mark.parametrize("more", [(), ("--except", "1")])
@pytest.mark.parametrize("go_in", [merge_here, squash_here])
def test_a_new_price_of_somebody_else_does_not_go_back_to_the_old_one_without_a_word(
    tried: Tried, go_in: Callable[[Tried], None], more: tuple[str, ...]
) -> None:
    start = read(tried.mine, "rev-parse", "HEAD")
    theirs = change_elsewhere(tried, "docs/old.md", "This is finished.", "A cake costs 12.")
    keep_as_the_clean_up_has_it(tried, "docs/old.md", *more)
    edit(tried.there, "docs/index.md", "See how.md", "A cake costs 12. See how.md", "The price is in the index now")
    mine = take_in(tried, go_in)
    said = run(mine, "uninstall")
    then, between = f"git show {start[:12]}:docs/old.md", f"git show {theirs[:12]}:docs/old.md"
    assert (
        f"  - docs/old.md\n      then: {then}\n      during the try-out: {between}\n"
        "      now:  it isn't there any more\n"
    ) in said
    assert "This is finished." in mine.run_line(then).stdout
    assert "A cake costs 12." in mine.run_line(between).stdout
    assert "  - docs/old.md, which the clean-up took away\n" not in said
    assert "  - PLAN.md, and docs/plan.md goes\n" in said  # nobody else changed that one
    run(mine, "uninstall", "--apply")
    run(mine, *BACK)
    after = list_notes(mine)
    assert "docs/old.md" not in after
    assert after["PLAN.md"] == PLAN.encode()
    run(mine, *BACK, "docs/old.md")
    assert list_notes(mine)["docs/old.md"] == b"# Old\n\nThis is finished.\n"


def test_one_that_the_clean_up_cut_moved_or_merged_is_a_choice_when_somebody_else_changed_it(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.write("docs/index.md", "# Index\n\nSee how.md and plan.md.\n\n## Old\n\nThis is finished.\n")
    commit(tried.there, "4: Put the old one in another")
    edit(tried.there, "docs/plan.md", "Step 5 of the plan has words of its own.\n", "", "2: Shorten the plan")
    changed = {
        "docs/how.md": ("Way 19 goes", "Way 19 costs 12 and goes"),
        "PLAN.md": ("Step 5 of", "Step 5 costs 12 and is part of"),
        "docs/old.md": ("This is", "This costs 12 and is"),
    }
    for path, (old, new) in changed.items():
        change_elsewhere(tried, path, old, new)
    theirs = read(tried.mine, "rev-parse", "origin/main")
    assert keep(tried, "--apply").returncode == 1
    tried.there.git("rm", "-q", "docs/old.md")
    tried.there.git("checkout", "--ours", "--", "docs/how.md", "docs/plan.md")
    commit(tried.there, "All as the try-out has it")
    mine = take_in(tried)
    said = run(mine, "uninstall")
    for path in changed:
        assert f"      during the try-out: git show {theirs[:12]}:{path}\n      now:  " in said
    assert "      now:  docs/plan.md, where the clean-up put it. That one goes\n" in said
    left = list_notes(mine)
    run(mine, *BACK)
    after = list_notes(mine)
    assert after["docs/index.md"] == before["docs/index.md"]
    assert {path: after.get(path) for path in changed} == {path: left.get(path) for path in changed}
    assert after["docs/plan.md"] == left["docs/plan.md"]
    run(mine, *BACK, *changed)
    assert list_notes(mine) == before


def test_one_that_somebody_else_took_away_or_made_is_named_too(tried: Tried) -> None:
    tried.there.write("docs/parts.md", "# Parts\n\nA hinge.\n")
    commit(tried.there, "5: Write the parts down")
    change_elsewhere(tried, "AGENTS.md", "# Rules", "# The rules")  # which Git can join
    theirs = tried.mine.at(tried.mine.path.parent / "theirs")
    theirs.git("rm", "-q", "docs/how.md", "docs/old.md")
    theirs.write("docs/parts.md", "# Parts\n\nA hinge costs 12.\n")
    commit(theirs, "Away with those, and what the parts cost")
    theirs.git("push", "-q", "origin", "main")
    tried.mine.git("pull", "-q", "--ff-only", "origin", "main")
    assert keep(tried, "--apply").returncode == 1
    tried.there.git("checkout", "--ours", "--", "docs/how.md", "docs/parts.md")
    commit(tried.there, "All as the try-out has it")
    mine = take_in(tried)
    said = run(mine, *BACK)
    for path in ("docs/how.md", "docs/old.md"):
        assert f":{path}\n      during the try-out: somebody took {path} away\n" in said
    assert "  - docs/parts.md, which the clean-up made: the project got one there too during the try-out\n" in said
    after = list_notes(mine)
    assert "docs/old.md" not in after
    assert after["docs/how.md"] == HOW.replace("Way 19 goes like this.\n", "").encode()
    assert after["docs/parts.md"] == b"# Parts\n\nA hinge.\n"


def test_one_that_is_as_it_was_after_all_comes_back_without_a_question(tried: Tried) -> None:
    before = list_notes(tried.mine)
    theirs = change_elsewhere(tried, "docs/old.md", "This is finished.", "A cake costs 12.")
    tried.mine.git("revert", "--no-edit", theirs)
    mine = take_in(tried)
    assert "during the try-out" not in run(mine, *BACK)
    assert list_notes(mine) == before


def test_a_branch_from_before_the_starting_point_changed_only_what_it_changed_itself(bare_repo: Repo) -> None:
    mine = bare_repo
    mine.write("docs/how.md", "# How\n\nThe first way.\n")
    mine.write("docs/old.md", "# Old\n\nThis is finished.\n")
    commit(mine, "The first notes")
    mine.git("switch", "-q", "-c", "older")
    edit(mine, "docs/old.md", "This is finished.", "A cake costs 12.")
    mine.git("switch", "-q", "main")
    mine.write("docs/how.md", HOW)
    commit(mine, "Another way")
    assert mine.keeper("try-out", "start").returncode == 0
    there = mine.at(find_folder(mine))
    there.write("docs/how.md", "# How\n\nShort.\n")
    there.git("rm", "-q", "docs/old.md")
    commit(there, "1: Shorten them")
    mine.git("merge", "-q", "--no-edit", "older")
    tried = Tried(mine, there, there.path.name.rpartition("-try-out-")[2])
    keep_as_the_clean_up_has_it(tried, "docs/old.md")
    take_in(tried)
    said = run(mine, "uninstall")
    assert "  - docs/how.md, as it was then\n" in said
    assert said.count("      during the try-out: ") == 1


def take_back_and_in_again(tried: Tried, *, beside: bool) -> str:
    """
    A commit takes the try-out out again, somebody changes a price, and another commit brings it back. Gives the one
    with the price.
    """
    mine = take_in(tried, squash_here)
    for commit_in in read(mine, "rev-parse", "HEAD", "HEAD^").splitlines():
        mine.git("revert", "--no-edit", commit_in)
    out = read(mine, "rev-parse", "HEAD")
    if beside:
        mine.git("switch", "-q", "-c", "again")
        mine.git("revert", "--no-edit", out)
        mine.git("switch", "-q", "main")
    edit(mine, "docs/old.md", "This is finished.", "A cake costs 12.")
    theirs = read(mine, "rev-parse", "HEAD")
    how = ("merge", "--no-edit", "again") if beside else ("revert", "--no-edit", out)
    assert mine.run("git", *how).returncode == 1
    mine.git("rm", "-q", "docs/old.md")
    mine.git("commit", "-q", "--no-verify", "--no-edit")
    return theirs


@pytest.mark.parametrize("beside", [False, True])
def test_a_new_price_from_while_the_try_out_was_taken_back_is_a_choice(tried: Tried, *, beside: bool) -> None:
    theirs = take_back_and_in_again(tried, beside=beside)
    said = run(tried.mine, "uninstall")
    assert f"      during the try-out: git show {theirs[:12]}:docs/old.md\n" in said
    assert said.count("      during the try-out: ") == 1
    run(tried.mine, *BACK)
    after = list_notes(tried.mine)
    assert "docs/old.md" not in after
    assert after["docs/how.md"] == HOW.encode()


def test_home_keeper_that_went_and_came_back_as_it_was_brings_no_question(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    run(mine, "uninstall", "--apply")
    commit(mine, "Without home-keeper")
    mine.git("revert", "--no-edit", "HEAD")
    assert "during the try-out: " not in run(mine, *BACK)
    assert list_notes(mine) == before


@pytest.mark.parametrize(
    ("words", "with_link"),
    [
        ("A cake costs 12.", False),
        ("This is finished.", False),
        pytest.param("A cake costs 12.", True, marks=NEEDS_LINKS),
    ],
)
def test_one_that_somebody_else_moved_is_shown_in_its_new_place(tried: Tried, words: str, *, with_link: bool) -> None:
    change_elsewhere(tried, "AGENTS.md", "# Rules", "# The rules")  # which Git can join
    theirs = tried.mine.at(tried.mine.path.parent / "theirs")
    theirs.git("mv", "docs/old.md", "docs/prices.md")
    commit(theirs, "Another place")
    theirs.write("docs/prices.md", f"# Old\n\n{words}\n")
    if with_link:
        (theirs.path / "docs/old.md").symlink_to("prices.md")
    theirs.git("add", "-A")
    theirs.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "What it costs")
    theirs.git("push", "-q", "origin", "main")
    tried.mine.git("pull", "-q", "--ff-only", "origin", "main")
    keep(tried, "--apply")
    tried.there.run("git", "rm", "-q", "-f", "--ignore-unmatch", "docs/old.md", "docs/prices.md")
    commit(tried.there, "Without it, as the try-out has it")
    mine = take_in(tried)
    new = f"git show {read(theirs, 'rev-parse', 'HEAD')[:12]}:docs/prices.md"
    assert f"      during the try-out: somebody moved it: {new}\n" in run(mine, "uninstall")
    assert words in mine.run_line(new).stdout
    run(mine, *BACK)
    assert "docs/old.md" not in list_notes(mine)


def test_another_project_that_came_in_a_folder_brings_no_question(tried: Tried) -> None:
    """
    As "git subtree add" does it: its own commits have its files in the root.
    """
    before = list_notes(tried.mine)
    mine = take_in(tried)
    mine.git("switch", "-q", "--orphan", "other")
    mine.write("docs/how.md", "# How the other project works\n")
    mine.write("AGENTS.md", "# The other rules\n")
    commit(mine, "The other project")
    mine.git("switch", "-q", "main")
    mine.git("merge", "-q", "-s", "ours", "--no-commit", "--allow-unrelated-histories", "other")
    mine.git("read-tree", "--prefix=vendor/other/", "-u", "other")
    mine.git("commit", "-q", "--no-verify", "-m", "Add the other project")
    assert "during the try-out" not in run(mine, *BACK)
    after = list_notes(mine)
    assert {path: after[path] for path in before} == before


def test_it_says_so_when_git_cannot_tell_what_somebody_else_changed(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried, squash_here)
    commit_of_start = read(mine, "rev-parse", tried.starting_point)
    there = clone(mine, "--depth", "1", "--branch", "main")
    said = run(there, "uninstall")
    assert "during the try-out" not in said  # nothing can come back without the starting point
    there.git("fetch", "-q", "--depth", "1", "origin", commit_of_start)
    said = run(there, *BACK)
    assert "What changed in them during the try-out can't all be told: this copy of the project has only" in said
    assert "git fetch --unshallow" in said
    assert list_notes(there) == before


def test_it_says_so_when_the_project_got_home_keeper_in_another_way_too(tried: Tried) -> None:
    tried.mine.write(CONFIG, "{}")
    commit(tried.mine, "Home-keeper by hand")
    keep_as_the_clean_up_has_it(tried, CONFIG)
    mine = take_in(tried)
    assert "can't all be told: Git doesn't show one clear moment when home-keeper came into" in run(mine, "uninstall")


# Something else in the old place


OLD_PLACES = ("PLAN.md", "docs/old.md")  # of one that moved, and of one that the clean-up took away


def fill_old_places(mine: Repo) -> None:
    for place in OLD_PLACES:
        mine.write(place, "Something else.\n")


def check_old_places_stay(mine: Repo) -> None:
    """
    They are named before the yes, and are as they were after it, while the others come back.
    """
    before = list_notes(mine)
    said = run(mine, "uninstall")
    for place in OLD_PLACES:
        assert f"  - {place}\n      then: git show " in said
        assert f"      now:  {place}, which is something else by now" in said
    assert list_notes(mine) == before
    run(mine, *BACK)
    after = list_notes(mine)
    assert {after[place] for place in OLD_PLACES} == {b"Something else.\n"}
    assert after["docs/how.md"] == HOW.encode()
    assert "docs/plan.md" in after


def test_what_is_committed_in_an_old_place_by_now_is_not_overwritten(tried: Tried) -> None:
    mine = take_in(tried)
    fill_old_places(mine)
    commit(mine, "Something else")
    check_old_places_stay(mine)


def test_what_is_not_committed_in_an_old_place_is_not_overwritten_by_name_either(tried: Tried) -> None:
    mine = take_in(tried)
    fill_old_places(mine)
    for place in OLD_PLACES:
        assert f"{place} would be lost" in refuse(mine, *BACK, place)
    check_old_places_stay(mine)


def test_what_git_ignores_in_an_old_place_is_not_overwritten_by_name_either(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write(".gitignore", "".join(f"/{place}\n" for place in OLD_PLACES))
    commit(mine, "Leave them out")
    fill_old_places(mine)
    for place in OLD_PLACES:
        assert f"{place} would be lost" in refuse(mine, *BACK, place)
    check_old_places_stay(mine)


def test_a_folder_in_an_old_place_stays(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write("PLAN.md/drawing.txt", "A door.\n")
    run(mine, *BACK)
    assert (mine.path / "PLAN.md/drawing.txt").read_text(encoding="utf-8") == "A door.\n"
    assert list_notes(mine)["docs/plan.md"] == PLAN.encode()


@NEEDS_LINKS
def test_nothing_is_written_through_a_link_that_came_since(tried: Tried) -> None:
    mine = take_in(tried)
    outside = mine.path.parent / "outside"
    (mine.path / "docs").rename(outside)
    (mine.path / "docs").symlink_to(outside, target_is_directory=True)
    before = {path.name: path.read_bytes() for path in outside.iterdir()}
    said = run(mine, *BACK)
    assert "  - docs/how.md can't come back: docs is a link now\n" in said
    assert {path.name: path.read_bytes() for path in outside.iterdir()} == before
    assert is_out(mine)


# What a clean-up can do with a name


def test_a_move_to_other_capitals_comes_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.git("mv", "docs/index.md", "docs/INDEX.md")
    commit(tried.there, "5: Index in capitals")
    mine = take_in(tried)
    assert "docs/INDEX.md" in list_notes(mine)
    run(mine, *BACK)
    assert list_notes(mine) == before


@NEEDS_ONE_SPELLING
def test_one_that_the_clean_up_wrote_anew_in_other_capitals_comes_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.git("rm", "-q", "docs/index.md")
    tried.there.write("docs/INDEX.md", "# Where it all is\n\nLook around.\n")
    commit(tried.there, "5: Write the index anew")
    mine = take_in(tried)
    assert "  - docs/index.md, and docs/INDEX.md goes\n" in run(mine, "uninstall")
    run(mine, *BACK)
    assert list_notes(mine) == before


@NEEDS_ONE_SPELLING
def test_a_move_to_the_name_of_another_note_in_other_capitals_brings_both_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.git("mv", "docs/plan.md", "docs/OLD.md")
    commit(tried.there, "5: The plan is old")
    mine = take_in(tried)
    run(mine, *BACK)
    assert list_notes(mine) == before


@NEEDS_ONE_SPELLING
def test_one_in_other_capitals_that_changed_since_stays_until_it_is_chosen(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.git("rm", "-q", "docs/index.md")
    tried.there.write("docs/INDEX.md", "# Where it all is\n\nLook around.\n")
    commit(tried.there, "5: Write the index anew")
    mine = take_in(tried)
    mine.write("docs/INDEX.md", CHANGED)
    assert "docs/INDEX.md would be lost" in refuse(mine, *BACK, "docs/index.md")
    commit(mine, "Another index")
    run(mine, "uninstall", "--apply")
    run(mine, *BACK)
    assert list_notes(mine)["docs/INDEX.md"] == CHANGED.encode()
    run(mine, *BACK, "docs/index.md")
    assert list_notes(mine) == before


@NEEDS_ONE_SPELLING
def test_a_committed_note_of_the_person_in_other_capitals_can_make_room(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    mine.write("docs/OLD.md", CHANGED)
    commit(mine, "Another old one")
    run(mine, "uninstall", "--apply")
    run(mine, *BACK)
    assert list_notes(mine)["docs/OLD.md"] == CHANGED.encode()
    run(mine, *BACK, "docs/old.md")
    assert list_notes(mine) == before


def test_a_move_into_a_folder_with_its_own_old_name_comes_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.path.joinpath("PLAN.md").mkdir()
    tried.there.git("mv", "docs/plan.md", "PLAN.md/plan.md")
    commit(tried.there, "5: A folder for the plan")
    mine = take_in(tried)
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_a_folder_with_something_else_in_it_keeps_the_note_where_it_is(tried: Tried) -> None:
    tried.there.path.joinpath("PLAN.md").mkdir()
    tried.there.git("mv", "docs/plan.md", "PLAN.md/plan.md")
    commit(tried.there, "5: A folder for the plan")
    mine = take_in(tried)
    (mine.path / "PLAN.md/drawings").mkdir()
    for name, why in (("PLAN.md", ": PLAN.md can't come back: PLAN.md is a folder now"), ("PLAN", "")):
        assert f"{name} is no old note that can come back{why}. Nothing was changed." in refuse(mine, *BACK, name)
    for _ in range(2):
        assert "  - PLAN.md can't come back: PLAN.md is a folder now\n" in run(mine, *BACK)
        assert (mine.path / "PLAN.md/plan.md").read_text(encoding="utf-8") == PLAN
    assert is_out(mine)


def make_index_a_folder(tried: Tried, *names: str) -> None:
    tried.there.git("rm", "-q", "docs/index.md")
    for name in names:
        tried.there.write(f"docs/index.md/{name}", f"# {name}\n\nWritten anew.\n")
    commit(tried.there, "5: A folder for the index")


def test_what_the_clean_up_wrote_in_the_place_of_a_note_goes_when_that_comes_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    make_index_a_folder(tried, "new.md")
    mine = take_in(tried)
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_what_the_clean_up_wrote_in_the_place_of_a_note_stays_when_that_cannot_come_back(tried: Tried) -> None:
    names = ("new.md", "more.md")
    make_index_a_folder(tried, *names)
    mine = take_in(tried)
    said = run(mine, *BACK)
    assert "  - docs/index.md can't come back: docs/index.md is a folder now\n" in said
    after = list_notes(mine)
    for name in names:
        assert f"  - docs/index.md/{name}, which the clean-up made: it is in the place of docs/index.md\n" in said
        assert f"docs/index.md/{name}" in after


def test_a_move_over_another_note_brings_both_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    tried.there.git("mv", "-f", "docs/plan.md", "docs/how.md")
    commit(tried.there, "5: The plan is how")
    mine = take_in(tried)
    run(mine, *BACK)
    assert list_notes(mine) == before


@NEEDS_LINKS
def test_the_link_that_a_clean_up_left_makes_room(tried: Tried) -> None:
    before = list_notes(tried.mine)
    (tried.there.path / "PLAN.md").symlink_to("docs/plan.md")
    commit(tried.there, "5: Leave a link")
    mine = take_in(tried)
    run(mine, *BACK)
    assert not (mine.path / "PLAN.md").is_symlink()
    assert list_notes(mine) == before


def test_one_that_the_clean_up_made_goes_unless_another_note_uses_it(tried: Tried) -> None:
    tried.there.write("docs/parts.md", "# Parts\n\nA hinge.\n")
    tried.there.write("docs/index.md", "# Index\n\nSee how.md, old.md, plan.md and parts.md.\n")
    commit(tried.there, "5: Write the parts down")
    mine = take_in(tried)
    assert "  - docs/parts.md goes, because the clean-up made it\n" in run(mine, "uninstall")
    mine.write("docs/index.md", "# Index\n\nThe parts are in parts.md, the plan is in plan.md.\n")
    mine.write(".claude/skills/one/SKILL.md", "Such as docs/plan.md.\n")
    commit(mine, "A shorter index")
    said = run(mine, *BACK)
    assert "  - docs/parts.md, which the clean-up made: docs/index.md links to it\n" in said
    assert "  - docs/index.md links to docs/plan.md, which goes\n" in said
    assert "SKILL.md links to" not in said
    assert "docs/parts.md" in list_notes(mine)


def test_a_file_that_names_a_note_that_went_is_listed_with_the_line_and_left_alone(tried: Tried) -> None:
    tool = '#!/bin/sh\ncat "$ROOT/docs/plan.md"\ncat docs/planning.md docs/how.md\n'
    tried.there.write("docs/parts.md", "# Parts\n\nA hinge.\n")
    tried.there.write("tool.sh", tool)
    tried.there.write("docs/draw.py", 'PLACE = "."\nPARTS = "parts.md"\n')
    commit(tried.there, "5: Write the parts down")
    mine = take_in(tried)
    mine.write("loose.txt", "See docs/plan.md.\n")
    for more in (("uninstall",), BACK):
        said = run(mine, *more)
        listed = said.split("These files name a note that goes then, and aren't changed:\n")[1].splitlines()[:3]
        assert listed == [
            "  - docs/draw.py, line 2: docs/parts.md",
            "  - loose.txt, line 1: docs/plan.md",
            "  - tool.sh, line 2: docs/plan.md",
        ]
        assert said.count(", line ") == 3
    assert (mine.path / "tool.sh").read_text(encoding="utf-8") == tool


# The line of home-keeper in the rules, and line ends


def test_rules_that_got_the_line_after_the_try_out_come_back(tried: Tried) -> None:
    before = list_notes(tried.mine)
    rules = (tried.there.path / "AGENTS.md").read_text(encoding="utf-8")
    line = next(line for line in rules.splitlines(keepends=True) if KEEP_OUT in line)
    tried.there.write("AGENTS.md", rules.replace(f"\n{line}", ""))
    commit(tried.there, "5: Rules without the line")
    mine = take_in(tried)
    mine.write("AGENTS.md", (mine.path / "AGENTS.md").read_text(encoding="utf-8") + f"\n{line}")
    commit(mine, "The line that setup asks for")
    assert "  - AGENTS.md, as it was then\n" in run(mine, "uninstall")
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_rules_that_got_another_line_since_are_a_choice(tried: Tried) -> None:
    mine = take_in(tried)
    rules = (mine.path / "AGENTS.md").read_text(encoding="utf-8")
    mine.write("AGENTS.md", rules + "- Run the tests of what you change.\n")
    commit(mine, "A line about tests")
    assert "      now:  AGENTS.md\n" in run(mine, "uninstall")
    run(mine, *BACK)
    after = (mine.path / "AGENTS.md").read_text(encoding="utf-8")
    assert "- Run the tests of what you change.\n" in after
    assert KEEP_OUT not in after


def test_line_ends_of_windows_are_no_change(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    mine.git("config", "core.autocrlf", "true")
    for path in list_notes(mine):
        (mine.path / path).unlink()
    mine.git("checkout", "--", ".")
    assert b"\r\n" in list_notes(mine)["docs/how.md"]
    run(mine, *BACK)
    assert list_notes(mine) == {path: text.replace(b"\n", b"\r\n") for path, text in before.items()}


# On another computer, and a record that is of no use


def clone(mine: Repo, *how: str) -> Repo:
    there = mine.at(mine.path.parent / "clone")
    mine.git("clone", "-q", "--no-local", *how, str(mine.path), str(there.path))
    return there


def test_on_another_computer_they_come_back_too(tried: Tried) -> None:
    before = list_notes(tried.mine)
    there = clone(take_in(tried, squash_here))
    run(there, *BACK)
    assert is_out(there)
    assert list_notes(there) == before


def test_on_another_computer_without_the_commit_the_notes_stay_as_they_are(tried: Tried) -> None:
    there = clone(take_in(tried, squash_here), "--depth", "1")
    before = set(list_notes(there))
    said = run(there, *BACK)
    assert is_out(there)
    assert "can't come back: Git doesn't have the commit with them here" in said
    assert set(list_notes(there)) == before


def test_a_record_that_leads_elsewhere_or_is_damaged_does_not_keep_it_in(tried: Tried) -> None:
    mine = take_in(tried)
    mine.write("../outside.md", "Of somebody else.\n")
    settings = json.loads((mine.path / CONFIG).read_text(encoding="utf-8"))
    record = settings["try_out"]
    blob = record["notes"]["docs/plan.md"]
    elsewhere = ["docs/../../outside.md", ".git/note.md", ".GIT/note.md", ".home-keeper/note.md", "/x.md", "orders.py"]
    records = [
        "a word",
        {"notes": []},
        {**record, "starting_commit": "abc"},
        {**record, "notes": {**record["notes"], "docs/how.md": "abc"}},
        {**record, "moved": {"docs/nothing.md": "PLAN.md"}},
        *({**record, "notes": {**record["notes"], path: blob}} for path in elsewhere),
        *({**record, "moved": {"docs/plan.md": path}} for path in elsewhere),
        {**record, "moved": {"docs/plan.md": "../outside.md"}},
    ]
    for one in records:
        mine.write(CONFIG, json.dumps({**settings, "try_out": one}))
        said = run(mine, "uninstall")
        assert "can't come back: what .home-keeper/config.json remembers of the try-out is damaged.\n" in said, one
    commit(mine, "Edit the settings")
    before = set(list_notes(mine))
    assert "is damaged.\n" in run(mine, *BACK)
    assert is_out(mine)
    assert set(list_notes(mine)) == before
    assert (mine.path.parent / "outside.md").read_text(encoding="utf-8") == "Of somebody else.\n"


@NEEDS_CLOSED_FILES
@pytest.mark.parametrize("path", ["loose.md", "docs/how.md", "AGENTS.md"])
def test_a_note_that_cannot_be_read_does_not_keep_it_in(tried: Tried, path: str) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    file = mine.path / path
    if not file.exists():
        mine.write(path, "Something of the person.\n")
        before[path] = file.read_bytes()
    file.chmod(0)
    said = run(mine, "uninstall")
    assert (
        f"The old notes, from before the try-out, can't come back: {path} can't be read: Permission denied.\n" in said
    )
    run(mine, *BACK)
    assert is_out(mine)
    file.chmod(0o644)
    assert (mine.path / "docs/plan.md").exists()
    run(mine, *BACK)
    assert list_notes(mine) == before


def test_settings_that_nobody_can_read_do_not_hide_the_old_notes(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    mine.write(CONFIG, "{ half a")
    run(mine, *BACK, "--lose-changes")
    assert is_out(mine)
    assert list_notes(mine) == before


# Saved by the person while the command runs


def save_meanwhile(repo: Repo, path: str, words: str) -> None:
    """
    At a fixed moment: when the command asks Git for the last old note, a filter of the project saves these words. By
    then the command has looked at every note, and has changed nothing yet.
    """
    (repo.path.parent / "words").write_bytes(words.encode())
    (repo.path / ".git/info").mkdir(exist_ok=True)
    (repo.path / ".git/info/attributes").write_text("docs/old.md filter=save\n", encoding="utf-8")
    repo.git("config", "filter.save.smudge", f"mv ../words {path}; cat")


@pytest.mark.parametrize("path", ["docs/how.md", "docs/plan.md", "AGENTS.md"])
def test_what_is_saved_while_it_runs_is_never_lost(tried: Tried, path: str) -> None:
    mine = take_in(tried)
    save_meanwhile(mine, path, CHANGED)
    said = refuse(mine, *BACK)
    assert f"{path} was changed meanwhile, and was left as it is" in said
    assert list_notes(mine)[path] == CHANGED.encode()
    assert not is_out(mine)
    run(mine, *BACK)
    assert is_out(mine)
    after = list_notes(mine)
    assert after[path] == CHANGED.encode()
    assert "docs/old.md" in after


def test_rules_that_are_saved_while_it_runs_only_lose_the_line(tried: Tried) -> None:
    mine = take_in(tried)
    rules = (mine.path / "AGENTS.md").read_text(encoding="utf-8")
    assert KEEP_OUT in rules
    save_meanwhile(mine, "AGENTS.md", f"{rules}\nAsk before you bake.\n")
    run(mine, "uninstall", "--apply")
    after = (mine.path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Ask before you bake.\n" in after
    assert KEEP_OUT not in after


def test_a_hook_that_is_saved_while_it_runs_stays(tried: Tried) -> None:
    mine = take_in(tried)
    run(mine, "hooks", "claude", "--write")
    commit(mine, "Hooks")
    settings = json.loads((mine.path / ".claude/settings.json").read_text(encoding="utf-8"))
    save_meanwhile(mine, ".claude/settings.json", json.dumps({**settings, "model": "one"}))
    run(mine, "uninstall", "--apply")
    assert json.loads((mine.path / ".claude/settings.json").read_text(encoding="utf-8")) == {"model": "one"}


# Stopped halfway


@NEEDS_READ_ONLY
def test_after_a_stop_halfway_the_same_command_does_the_rest(tried: Tried) -> None:
    before = list_notes(tried.mine)
    mine = take_in(tried)
    docs = mine.path / "docs"
    docs.chmod(0o555)
    try:
        said = refuse(mine, *BACK)
    finally:
        docs.chmod(0o755)
    assert "It stopped at the old note " in said
    assert "home_keeper.py uninstall --apply --old-notes" in said
    assert not is_out(mine)
    run(mine, *BACK)
    assert is_out(mine)
    assert list_notes(mine) == before
