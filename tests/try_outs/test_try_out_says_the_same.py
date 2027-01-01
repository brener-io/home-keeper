"""
How far a try-out is, and what can still be done with it: try-out, its result screen, keep and remove say the same.
"""

from __future__ import annotations

import re
import shlex
import shutil
from collections.abc import Callable, Generator
from typing import NamedTuple

import pytest
from conftest import MODULES, Repo
from with_try_outs import (
    HOW,
    Tried,
    add_server,
    commit,
    edit_mine,
    keep,
    keep_well,
    list_branches,
    merge_here,
    push_from_elsewhere,
    read,
    squash_here,
)

NO_PLAN = "There is no plan to compare it with, so nobody can tell if all of it is done."


def look(tried: Tried, where: Repo | None = None) -> str:
    done = (where or tried.mine).keeper("try-out")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def draw(tried: Tried, where: Repo | None = None) -> str:
    done = (where or tried.mine).keeper("try-out", "result", env={"COLUMNS": "80"})
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def remove(tried: Tried, *more: str) -> str:
    done = tried.mine.keeper("try-out", "remove", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def list_choices(drawn: str) -> list[str]:
    """
    What the person can choose, at the foot of the screen.
    """
    foot = " ".join(drawn.rpartition("╠")[2].replace("║", " ").split())
    return [choice.strip() for choice in re.findall(r"\[\d+\] ([^\[╚]+)", foot)]


def read_text(drawn: str) -> str:
    """
    As one line, for a sentence that goes on.
    """
    return " ".join(drawn.replace("║", " ").split())


# The first line of try-out


def read_first(tried: Tried, where: Repo | None = None) -> str:
    return look(tried, where).splitlines()[0]


def test_when_the_settings_cannot_be_read_it_still_lists_what_is_there(tried: Tried) -> None:
    before = look(tried).splitlines()
    break_the_settings(tried)
    first, *rest = look(tried).splitlines()
    assert first.startswith("How far it is: can't tell. ")
    assert "Put that right there and commit it." in first
    assert set(rest) == {*before[1:], "  - 2: Break the settings"}


def test_in_the_project_it_first_has_to_come_into_the_branch_that_they_are_on(tried: Tried) -> None:
    keep_well(tried, "--apply")
    tried.mine.git("branch", "feature")
    merge_here(tried)
    assert read_first(tried) == (
        "How far it is: in your project. All of it is in main. "
        "The separate folder can go: home_keeper.py try-out remove"
    )
    merge_on_the_server(tried)
    tried.mine.git("fetch", "-q")
    tried.mine.git("remote", "set-head", "origin", "main")
    tried.mine.git("switch", "-q", "feature")
    assert read_first(tried) == (
        "How far it is: in your project. All of it is in origin/main. To go on: home_keeper.py try-out keep"
    )


def test_it_says_when_a_branch_has_work_of_it_already(tried: Tried) -> None:
    merge_by_hand(tried)
    keep_well(tried, "--apply")
    assert read_first(tried) == (
        "How far it is: ready. Work of the try-out is in main already, but going back isn't ready yet. "
        "To go on: home_keeper.py try-out keep"
    )


def test_what_needs_a_branch_of_their_own_says_so(tried: Tried) -> None:
    assert keep(tried, "--apply", "--except", "2").returncode == 1
    tried.mine.git("switch", "-q", "--detach")
    assert read_first(tried) == (
        "How far it is: parts taken out, not ready yet. "
        "To go on, from a branch of your own: home_keeper.py try-out keep"
    )


def make_it_ready(tried: Tried) -> None:
    keep_well(tried, "--apply")


def follow(tried: Tried, first: str, where: Repo | None = None) -> None:
    """
    Runs the Git command in the line, as somebody who does what it says.
    """
    command = first.rpartition(": git ")[2].partition(". After that")[0]
    (where or tried.mine).git(*shlex.split(command))


def lose_the_plan_too(before: str) -> str:
    """
    The first line from before, once the folder is made again. The plan isn't in Git, so it doesn't come back with it.
    """
    return before.replace("is: ready.", f"is: ready. {NO_PLAN}")


def break_the_settings(tried: Tried) -> None:
    tried.there.write(".home-keeper/config.json", "{")
    commit(tried.there, "2: Break the settings")


@pytest.mark.parametrize("prepare", [make_it_ready, break_the_settings])
def test_without_its_folder_the_first_line_says_how_to_bring_it_back(
    tried: Tried, prepare: Callable[[Tried], None]
) -> None:
    prepare(tried)
    before = read_first(tried)
    lose_the_folder(tried)
    first = read_first(tried)
    assert "Its folder is gone. Bring it back first: git worktree add --force " in first
    assert first.endswith(" After that, look again: home_keeper.py try-out")
    follow(tried, first)
    assert read_first(tried) == lose_the_plan_too(before)


def test_when_another_branch_is_open_in_its_folder_the_first_line_says_how_to_go_back(tried: Tried) -> None:
    keep_well(tried, "--apply")
    before = read_first(tried)
    go_to_another_branch(tried)
    first = read_first(tried)
    assert first.startswith("How far it is: ready. Another branch is open in its folder. Go back to its own there: ")
    follow(tried, first, tried.there)
    assert read_first(tried) == before


def test_when_its_folder_is_another_project_now_the_first_line_says_so(tried: Tried) -> None:
    keep_well(tried, "--apply")
    before = read_first(tried)
    lose_the_folder(tried)
    tried.there.path.mkdir()
    tried.there.git("init", "-q")
    first = read_first(tried)
    assert "Its folder is another project now. Move that away, and make it again: git worktree add " in first
    shutil.rmtree(tried.there.path)
    follow(tried, first)
    assert read_first(tried) == lose_the_plan_too(before)


def test_when_it_cannot_tell_it_still_says_which_branch_has_it(tried: Tried) -> None:
    merge_by_hand(tried)
    break_the_settings(tried)
    first = read_first(tried)
    assert first.startswith("How far it is: can't tell. ")
    assert "Work of the try-out is in main already, but going back isn't ready yet." in first
    assert "Nothing was changed" not in first


def test_from_the_folder_of_the_try_out_the_first_line_is_the_same(tried: Tried) -> None:
    keep_well(tried, "--apply")
    assert read_first(tried, tried.there) == read_first(tried)


def test_somebody_who_starts_one_again_hears_how_far_the_first_one_is(tried: Tried) -> None:
    keep_well(tried, "--apply")
    done = tried.mine.keeper("try-out", "start")
    assert done.stdout.splitlines()[1] == read_first(tried)


# What can be left out


def test_once_their_newest_work_is_in_no_part_can_be_left_out_and_the_screen_says_why(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    assert list_choices(draw(tried)) == ["Keep all", "Keep all except...", "Keep nothing"]
    keep_well(tried, "--apply")
    drawn = draw(tried)
    assert list_choices(drawn) == ["Keep all", "Keep nothing"]
    assert "Your newest work is in the try-out already, so no number can be left out any more." in read_text(drawn)


def test_while_their_newest_work_is_half_in_the_screen_says_that_it_waits_for_a_choice(tried: Tried) -> None:
    tried.there.write("docs/how.md", HOW.replace("Way 2 goes like this.", "Way 2 is short."))
    commit(tried.there, "1: Shorten it more")
    edit_mine(tried, "docs/how.md", "Way 2 goes like this.", "Way 2 goes like that.")
    assert keep(tried, "--apply").returncode == 1
    drawn = draw(tried)
    assert list_choices(drawn) == ["Keep all", "Keep nothing"]
    assert "Your newest work is only half in, and waits for your choice." in read_text(drawn)


def test_ready_without_newer_work_a_part_can_still_be_left_out(tried: Tried) -> None:
    said = keep_well(tried, "--apply")
    assert "  2: Move the plan to docs. Put back the third step\n" in said
    assert "To leave numbers out after all: home_keeper.py try-out keep --apply --except 2 4\n" in said
    drawn = draw(tried)
    assert list_choices(drawn) == ["Keep all", "Keep all except...", "Keep nothing"]
    assert "newest work" not in read_text(drawn)
    assert "Taken out: 4.\n" in keep_well(tried, "--apply", "--except", "4")
    assert (tried.there.path / "docs/old.md").exists()


def test_merged_into_it_by_hand_their_work_leaves_no_number_to_leave_out(tried: Tried) -> None:
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.there.git("merge", "-q", "--no-edit", "main")
    assert list_choices(draw(tried)) == ["Keep all", "Keep nothing"]
    assert "--except" not in keep_well(tried)
    assert "can't be taken out any more" in keep(tried, "--apply", "--except", "2").stderr


# Merged by hand, so that no settings remember where it began


def merge_by_hand(tried: Tried) -> str:
    tried.mine.git("merge", "-q", "--no-ff", "--no-edit", tried.branch)
    return "main"


def merge_as_one_commit(tried: Tried) -> str:
    squash_here(tried)
    return "main"


def merge_on_the_server(tried: Tried) -> str:
    """
    The person's own branch doesn't have it yet.
    """
    add_server(tried)
    tried.mine.git("push", "-q", "origin", f"{tried.branch}:main")
    return "origin/main"


def finish(tried: Tried) -> None:
    """
    What the choice leads to. After a merge as one commit, both sides have added the settings.
    """
    if keep(tried, "--apply").returncode:
        assert read(tried.there, "diff", "--name-only", "--diff-filter=U") == ".home-keeper/config.json"
        tried.there.git("checkout", "--ours", "--", ".home-keeper/config.json")
        tried.there.git("add", "--all")
        tried.there.git("commit", "-q", "--no-edit")
    merge_here(tried)


BY_HAND = pytest.mark.parametrize("go_in", [merge_by_hand, merge_as_one_commit, merge_on_the_server])


@BY_HAND
def test_after_a_merge_by_hand_the_screen_offers_to_finish_it_first(
    tried: Tried, go_in: Callable[[Tried], str]
) -> None:
    place = go_in(tried)
    drawn = draw(tried)
    assert list_choices(drawn) == ["Finish it", "Remove the separate folder"]
    assert f"now all of it is in {place}, but going back isn't ready yet later" in read_text(drawn)
    finish(tried)
    drawn = draw(tried)
    assert list_choices(drawn) == ["Remove the separate folder"]
    assert "all of it is in main, so the separate folder can go" in read_text(drawn)


@BY_HAND
def test_remove_warns_that_going_back_is_not_ready_and_still_removes(
    tried: Tried, go_in: Callable[[Tried], str]
) -> None:
    start = read(tried.mine, "rev-parse", tried.starting_point)
    place = go_in(tried)
    warning = f"All of it is in {place}, but going back isn't ready yet: no settings there remember where it began.\n"
    looked = remove(tried)
    assert looked.startswith(warning)
    assert "To finish that first: home_keeper.py try-out keep\n" in looked
    removed = remove(tried, "--apply")
    assert removed.startswith(warning)
    assert "To finish that first" not in removed
    assert not tried.there.path.exists()
    assert list_branches(tried.mine) == [tried.starting_point, "main"]
    assert read(tried.mine, "rev-parse", tried.starting_point) == start


@BY_HAND
def test_halfway_through_finishing_it_the_screen_and_remove_still_know_where_it_is(
    tried: Tried, go_in: Callable[[Tried], str]
) -> None:
    """
    What was written in the try-out has to go into the branch once more, and isn't there yet.
    """
    place = go_in(tried)
    keep(tried, "--apply")
    drawn = draw(tried)
    assert list_choices(drawn) == ["Finish it", "Remove the separate folder"]
    has_some = f"ork of the try-out is in {place} already, but going back isn't ready yet"
    assert has_some in read_text(drawn)
    assert remove(tried).startswith(f"W{has_some}: no settings there remember where it began.\n")
    remove(tried, "--apply", "--lose-changes")
    assert list_branches(tried.mine) == [tried.starting_point, "main"]


def test_in_another_branch_than_the_one_that_they_are_on_it_is_found_too(tried: Tried) -> None:
    tried.mine.git("branch", "feature")
    merge_by_hand(tried)
    tried.mine.git("switch", "-q", "feature")
    drawn = draw(tried)
    assert list_choices(drawn) == ["Finish it", "Remove the separate folder"]
    assert "work of the try-out is in main already" in read_text(drawn)
    assert remove(tried).startswith("Work of the try-out is in main already")
    keep_well(tried, "--apply")
    merge_here(tried)
    assert list_choices(draw(tried)) == ["Remove the separate folder"]


def test_a_branch_that_was_made_from_the_try_out_has_its_work_too(tried: Tried) -> None:
    """
    Removing the try-out leaves that branch, so "Keep nothing" wouldn't be true.
    """
    tried.there.git("branch", "elsewhere")
    drawn = draw(tried)
    assert list_choices(drawn) == ["Finish it", "Remove the separate folder"]
    assert "work of the try-out is in elsewhere already" in read_text(drawn)
    remove(tried, "--apply", "--lose-changes")
    assert list_branches(tried.mine) == [tried.starting_point, "elsewhere", "main"]


@pytest.mark.parametrize("is_in", [False, True])
def test_from_the_folder_of_the_try_out_the_answers_are_the_same(tried: Tried, is_in: bool) -> None:
    if is_in:
        merge_by_hand(tried)
    assert draw(tried, tried.there) == draw(tried)
    looked = tried.there.keeper("try-out", "remove")
    assert (looked.returncode, looked.stdout) == (0, remove(tried))


def test_remove_has_no_warning_once_it_is_finished_or_not_in_a_branch_yet(tried: Tried) -> None:
    assert remove(tried).startswith("This goes when the try-out is removed:")
    keep_well(tried, "--apply")
    merge_here(tried)
    assert remove(tried).startswith("This goes when the try-out is removed:")


# What keep would refuse


def test_what_cannot_be_kept_now_is_not_offered_and_the_screen_says_why(tried: Tried) -> None:
    tried.mine.git("switch", "-q", "--detach")
    drawn = draw(tried)
    assert list_choices(drawn) == ["Decide later", "Keep nothing"]
    assert "you are not on a branch of your own" in read_text(drawn)


def leave_work_open(tried: Tried) -> str:
    tried.there.write("docs/how.md", HOW.replace("Way 3 goes", "Way 3 now goes"))
    return "that isn't committed: docs/how.md"


def go_to_another_branch(tried: Tried) -> str:
    tried.there.git("switch", "-q", "-c", "elsewhere", "main")
    return "isn't on the branch of the try-out"


def lose_the_folder(tried: Tried) -> str:
    shutil.rmtree(tried.there.path)
    return "is gone, and this needs it"


@pytest.mark.parametrize("spoil", [leave_work_open, go_to_another_branch, lose_the_folder])
@pytest.mark.parametrize("is_in", [False, True])
def test_what_keep_would_refuse_is_not_offered(tried: Tried, spoil: Callable[[Tried], str], is_in: bool) -> None:
    if is_in:
        merge_by_hand(tried)
    reason = spoil(tried)
    drawn = draw(tried)
    assert list_choices(drawn) == ["Decide later", "Remove the separate folder" if is_in else "Keep nothing"]
    assert reason in read_text(drawn)
    refused = keep(tried, "--apply")
    assert refused.returncode == 2
    assert reason in refused.stderr


def test_the_folder_comes_back_with_the_command_that_the_refusal_names(tried: Tried) -> None:
    lose_the_folder(tried)
    asked = re.findall(r"Bring it back first: git (.+)\. Nothing", keep(tried, "--apply").stderr)[0]
    tried.mine.git(*shlex.split(asked))
    assert "It is ready to go into main" in keep_well(tried, "--apply")


@pytest.mark.parametrize("is_in", [False, True])
def test_without_its_settings_it_cannot_be_kept_or_finished(tried: Tried, is_in: bool) -> None:
    tried.there.git("rm", "-q", ".home-keeper/config.json")
    commit(tried.there, "Remove the settings")
    if is_in:
        merge_by_hand(tried)
    drawn = draw(tried)
    assert list_choices(drawn) == ["Decide later", "Remove the separate folder" if is_in else "Keep nothing"]
    assert "the try-out has no settings any more" in read_text(drawn)
    assert "the try-out has no settings any more" in keep(tried, "--apply").stderr
    removed = remove(tried)
    assert ("going back isn't ready yet" in removed) == is_in
    assert ("That can't be finished yet: the try-out has no settings any more" in removed) == is_in
    assert "To finish that first" not in removed


# At every stage


class Said(NamedTuple):
    name: str  # of the stage, in the first line of try-out
    goes_on: str  # the command at the end of that line, after "try-out"
    choices: list[str]  # on the screen. Empty when there is no screen
    keep: str  # a part of what it says when it only looks
    warns: bool = False  # remove does


KEEP_OR_NOT = ["Keep all", "Keep all except...", "Keep nothing"]
ALL_OR_NOTHING = ["Keep all", "Keep nothing"]
NOT_NOW = ["Decide later", "Keep nothing"]
SAID = {
    "STOPPED": Said("stopped while it was being made", "remove", [], "a part of the try-out is gone"),
    "PART_GONE": Said("a part of it is gone", "remove", [], "a part of the try-out is gone"),
    "IN_PROJECT": Said("in your project", "remove", ["Remove the separate folder"], "Its folder and its branch can go"),
    "CANNOT_TELL": Said("can't tell", "", NOT_NOW, "the try-out has no settings any more"),
    "IN_PROJECT_NOT_FINISHED": Said(
        "in your project, not finished",
        "keep",
        ["Finish it", "Remove the separate folder"],
        "no settings there remember where it began",
        warns=True,
    ),
    "WAITS_FOR_CHOICE": Said("waits for your choice", "keep", ALL_OR_NOTHING, "Your newest work isn't in yet"),
    "NOT_ALL_DONE": Said(
        "not all of it is done",
        "result",
        ["Go on", "Keep only what is done", "Keep nothing"],
        "To keep only what is done",
    ),
    "PLAN_UNKNOWN": Said(
        "made, but maybe not all of it", "result", KEEP_OR_NOT, "so nobody can tell if all of it is done"
    ),
    "MADE": Said("made, and you can choose", "result", KEEP_OR_NOT, "To leave numbers out, add them"),
    "PARTS_TAKEN_OUT": Said("parts taken out, not ready yet", "keep", KEEP_OR_NOT, "Taken out: 2.\n"),
    "MADE_READY": Said("made ready", "keep", NOT_NOW, "you are not on a branch of your own"),
    "NEWER_ON_SERVER": Said(
        "the Git server has newer work",
        "keep",
        ALL_OR_NOTHING,
        "origin/main has work that main doesn't have yet",
    ),
    "NEWER_WORK": Said("your branch has newer work", "keep", ALL_OR_NOTHING, "main has newer commits"),
    "CORRECTED": Said(
        "the latest corrections aren't written down",
        "keep",
        ALL_OR_NOTHING,
        "the settings don't have the latest corrections",
    ),
    "READY": Said("ready", "keep", ALL_OR_NOTHING, "It is ready to go into main"),
}


def go_through_every_stage(tried: Tried) -> Generator[str]:
    """
    One try-out, from its start to where it is in the project. It stops at each stage, by the name that the script has.
    """
    mine, there = tried.mine, tried.there
    mark = read(mine, "for-each-ref", "--format=%(refname)", "refs/home-keeper")
    setup, start = read(mine, "rev-parse", mark), read(mine, "rev-parse", tried.starting_point)
    mine.git("update-ref", mark, "HEAD")  # where it is until the setup is in
    yield "STOPPED"
    mine.git("update-ref", mark, setup)
    tip = read(there, "rev-parse", "HEAD")
    there.git("reset", "-q", "--hard", "HEAD~3")
    yield "NOT_ALL_DONE"
    there.git("reset", "-q", "--hard", tip)
    plan = there.path / ".home-keeper/work/try-out/plan.json"
    kept_plan = plan.rename(mine.path.parent / "plan.json")
    yield "PLAN_UNKNOWN"
    kept_plan.rename(plan)
    yield "MADE"
    mine.git("branch", "-q", "-D", tried.starting_point)
    yield "PART_GONE"
    mine.git("branch", tried.starting_point, start)
    mine.git("switch", "-q", "-c", "by-hand")
    merge_by_hand(tried)
    yield "IN_PROJECT_NOT_FINISHED"
    mine.git("switch", "-q", "main")
    mine.git("branch", "-q", "-D", "by-hand")
    there.git("rm", "-q", ".home-keeper/config.json")
    commit(there, "Remove the settings")
    yield "CANNOT_TELL"
    there.git("reset", "-q", "--hard", "HEAD^")
    assert keep(tried, "--apply", "--except", "2").returncode == 1
    yield "PARTS_TAKEN_OUT"
    there.write("docs/index.md", "# Index\n\nSee how.md, old.md and PLAN.md.\n")
    commit(there, "Name the plan where it is")
    edit_mine(tried, "docs/how.md", "Way 19 goes", "Way 19 now goes")
    assert keep(tried, "--apply").returncode == 1
    yield "WAITS_FOR_CHOICE"
    there.git("add", "--all")
    there.git("commit", "-q", "--no-verify", "--no-edit")
    yield "READY"
    mine.git("switch", "-q", "--detach")
    yield "MADE_READY"
    mine.git("switch", "-q", "main")
    push_from_elsewhere(tried, "docs/how.md", "Way 4 goes", "Way 4 now goes")
    yield "NEWER_ON_SERVER"
    mine.git("merge", "-q", "--ff-only", "origin/main")
    yield "NEWER_WORK"
    keep_well(tried, "--apply")
    there.write("docs/index.md", "# Index\n\nSee how.md and PLAN.md.\n")
    commit(there, "Shorten the index")
    yield "CORRECTED"
    keep_well(tried, "--apply")
    merge_here(tried)
    yield "IN_PROJECT"


def test_at_every_stage_every_command_says_the_same(tried: Tried) -> None:
    """
    A new stage needs a line in SAID, and a stop on the way. Which ones there are is read from the script.
    """
    source = (MODULES / "try_outs/stage.py").read_text(encoding="utf-8")
    assert set(SAID) == set(re.findall(r"^    ([A-Z_]+) = ", source, re.MULTILINE))
    seen = set()
    for stage in go_through_every_stage(tried):
        seen.add(stage)
        said = SAID[stage]
        first = look(tried).splitlines()[0]
        assert (stage, first.startswith(f"How far it is: {said.name}. ")) == (stage, True), first
        assert (stage, first.endswith(f": home_keeper.py try-out {said.goes_on}".rstrip())) == (stage, True), first
        shown = tried.mine.keeper("try-out", "result", env={"COLUMNS": "80"})
        assert (stage, list_choices(shown.stdout)) == (stage, said.choices)
        assert (stage, shown.returncode) == (stage, 0 if said.choices else 2)
        kept = keep(tried)
        assert said.keep in kept.stdout + kept.stderr, stage
        # What is offered isn't refused, and what is refused isn't offered
        is_offered = bool(
            {"Keep all", "Keep only what is done", "Finish it", "Remove the separate folder"} & {*said.choices}
        )
        assert (stage, kept.returncode == 0) == (stage, is_offered)
        # The command that goes on isn't refused either, unless the line says what comes first
        is_refused = kept.returncode != 0 and said.goes_on == "keep"
        assert (stage, is_refused) == (stage, "a branch of your own" in first)
        leaves_out = bool({"Keep all except...", "Keep only what is done"} & {*said.choices})
        assert (stage, "--except" in kept.stdout) == (stage, leaves_out)
        assert (stage, "going back isn't ready yet" in remove(tried)) == (stage, said.warns)
    assert seen == set(SAID)


def test_the_page_for_picking_it_up_again_has_every_stage_by_its_name() -> None:
    page = (MODULES.parent.parent / "home-setup" / "TRY-OUT.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| ([^|]+?) \|", page.partition("\n## Pick it up again\n")[2], re.MULTILINE)
    assert sorted(rows) == sorted(["How far it is", "---", *(said.name for said in SAID.values())])
