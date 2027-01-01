"""
Keeps a try-out, all of it or without some numbers of its clean-up, up to where it can go into the person's branch.
"""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import find_changed_files, find_commit, git, split_names
from keeper.note_files.clean_up_plan import read_planned_places
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.rules import find_links
from keeper.settings import OWN_COMMAND
from keeper.try_out_place import TryOut, find_try_out
from keeper.try_outs.kept import (
    find_own_branch,
    is_part_of,
    is_their_own,
    name_branch,
)
from keeper.try_outs.loss import has_lost_git
from keeper.try_outs.make import explain, insist_it_can_go, take_the_only_turn
from keeper.try_outs.newest import (
    FOLLOWING,
    bring_in_newest,
    find_conflicts,
    find_last_merge,
    find_shared_notes,
    is_merging,
)
from keeper.try_outs.numbers import Commit, Numbers, find_builders, find_placed, find_shared, read_numbers
from keeper.try_outs.progress import name_numbers
from keeper.try_outs.record import record_try_out
from keeper.try_outs.splits import find_open_splits
from keeper.try_outs.stage import FoundStage, Stage, find_stage
from keeper.try_outs.view import COMMAND, say_how_to_make_it_again, tell_there_is_none, tell_what_is_open
from keeper.try_outs.way_in import (
    find_files_a_merge_takes,
    tell_files_in_the_way,
    tell_how_to_catch_up,
    tell_ways_in,
    tell_what_comes_along,
)
from keeper.wording import count_as, join_words, name_files, print_some, start_sentence

KEEP = f"{COMMAND} keep"


def keep_try_out(root: Path, applies: bool, leaves_out: list[int]) -> int:
    with take_the_only_turn(root) if applies else nullcontext():
        one = find_try_out(root)
        if not one:
            tell_there_is_none()
            return 0
        insist_it_can_go(root, one)
        found = find_stage(root, one)
        if not found.is_whole:
            raise SetupError(f"a part of the try-out is gone, so it can't be kept. What is left: {COMMAND}")
        insist_it_can_go_in(one, found)
        numbers = read_numbers(root, one)
        still_open = found.progress.open
        unknown = [f"{number}" for number in leaves_out if number not in {*numbers.kept, *numbers.out, *still_open}]
        if unknown:
            raise SetupError(f"the clean-up has no number {join_words(unknown)}. Nothing was changed.")
        is_done = found.stage is Stage.IN_PROJECT
        if not is_done:
            insist_it_can_be_read(one, found)
        # So the same command can run twice
        still_in = [number for number in sorted({*numbers.kept, *still_open}) if number in leaves_out]
        if still_in:
            insist_they_can_go(found, still_in, numbers, applies)
            insist_their_places_are_free(root, one, leaves_out)
        if applies:
            insist_none_is_open(one, found, leaves_out)
        # Asked by itself, because a merge can also be half done when all of it is in their branch already
        if applies and not is_merging(one) and not is_done:
            make_ready(root, one, found.mine, still_in, numbers)
            numbers, found = read_numbers(root, one), find_stage(root, one)
    return tell_stage(root, one, numbers, found, applies)


# What it does, in this order


def insist_it_can_be_kept(one: TryOut, found: FoundStage) -> None:
    """
    All that --apply can refuse before it is asked for numbers. The result screen asks this too, so that it offers
    nothing that is refused then.
    """
    insist_it_can_go_in(one, found)
    insist_it_can_be_read(one, found)
    if found.stage is not Stage.WAITS_FOR_CHOICE:
        insist_it_can_change(one, found.mine, [])


def insist_it_can_go_in(one: TryOut, found: FoundStage) -> None:
    if not is_their_own(one, found.mine):
        raise SetupError("you are not on a branch of your own, so there is nothing for it to go into. Go to one first.")


def insist_it_can_be_read(one: TryOut, found: FoundStage) -> None:
    """
    Its settings, and that its folder has its own branch open. Otherwise the work would land on another one.
    """
    is_there = one.folder.exists() and not has_lost_git(one.folder)
    if is_there and find_own_branch(one.folder) != one.branch_ref:
        raise SetupError(
            f"{one.folder} isn't on the branch of the try-out. Go back to it there: git switch {one.branch}. "
            "Nothing was changed."
        )
    if found.stage is Stage.CANNOT_TELL:
        raise SetupError(found.why)


def insist_none_is_open(one: TryOut, found: FoundStage, leaves_out: list[int]) -> None:
    """
    Of the numbers of the plan. What is in a branch already is finished first, for the way back.
    """
    still_open = [number for number in found.progress.open if number not in leaves_out]
    if still_open and not found.is_joined and not is_merging(one):
        less = (
            f" To keep only what is done, after the person's yes: {say_how_to_leave_out(still_open + leaves_out)}."
            if found.can_leave_out_what_is_open
            else ""
        )
        raise SetupError(
            f"not all of it is done. Still open: {name_numbers(still_open)}."
            f"{found.progress.say_what_is_missing(still_open)} home-setup goes on with that.{less} Nothing was changed."
        )


def say_how_to_leave_out(numbers: list[int]) -> str:
    return f"{KEEP} --apply --except {' '.join(f'{number}' for number in sorted({*numbers}))}"


def insist_they_can_go(found: FoundStage, going: list[int], numbers: Numbers, applies: bool) -> None:
    made = [number for number in going if number in numbers.kept]
    if found.stage is Stage.IN_PROJECT and not made:
        raise SetupError(
            f"{name_numbers(going)} can't be taken out, because that was never done, and the rest is in "
            f"{found.place} already. Nothing was changed."
        )
    if not applies:
        raise SetupError(
            "--except only counts together with --apply, after the person's yes: "
            f"{say_how_to_leave_out(going)}. Nothing was changed."
        )
    if not made:
        return
    named = name_numbers(made)
    place = found.place or found.part_in
    if place:
        what = "all of it is" if found.place else "work of the try-out is already"
        raise SetupError(f"{named} can't be taken out any more, because {what} in {place}. Nothing was changed.")
    if not found.can_leave_out:
        raise SetupError(
            f"{named} can't be taken out any more, because your newest work is in the try-out already, or on its way "
            "in. Nothing was changed."
        )


def insist_their_places_are_free(root: Path, one: TryOut, leaves_out: list[int]) -> None:
    """
    The text of a note whose place a split took is only where the plan put it, so it goes out with that split.
    """
    taken = [
        (split.number, path, number)
        for split in find_open_splits(root, one, leaves_out)
        for path, number in split.written_over
        if number in leaves_out
    ]
    if taken:
        by, path, number = taken[0]
        both = [*leaves_out, *(by for by, _, _ in taken)]
        raise SetupError(
            f"{number} can't be left out without {by}, because number {by} took the place of {path}. To leave out "
            f"both, after the person's yes: {say_how_to_leave_out(both)}. Nothing was changed."
        )


def make_ready(root: Path, one: TryOut, mine: str, leaves_out: list[int], numbers: Numbers) -> None:
    insist_it_can_change(one, mine, [commit for number in leaves_out for commit in numbers.kept.get(number, [])])
    insist_none_is_shared(one, leaves_out, numbers)
    if leaves_out:
        take_out(one, leaves_out, numbers)
        if find_broken_links(root, one, read_numbers(root, one)):
            return  # those are put right first, because that is still a part of the clean-up
    record_try_out(root, one)
    if not is_part_of(root, mine, one.branch_ref):
        bring_in_newest(one, mine)


def insist_it_can_change(one: TryOut, mine: str, going: list[Commit]) -> None:
    """
    Its folder is there, and nothing in it would be lost.
    """
    back = f"{say_how_to_make_it_again(one)}. Nothing was changed."
    if not one.folder.exists():
        raise SetupError(f"the folder {one.folder} is gone, and this needs it. Bring it back first: {back}")
    if has_lost_git(one.folder):
        raise SetupError(f"Git doesn't know the folder {one.folder} any more. Move it away, and make it again: {back}")
    changed = sorted(find_changed_files(one.folder))
    if changed:
        raise SetupError(
            f"there is work in {one.folder} that isn't committed: {name_files(changed)}. Look at that first. "
            "Nothing was changed."
        )
    insist_nothing_is_overwritten(one, mine, going)


def insist_nothing_is_overwritten(one: TryOut, mine: str, going: list[Commit]) -> None:
    """
    Git writes over a file that it ignores without a word, and no option stops that where it makes a commit. Taking a
    commit out is a merge too: from that commit to the one before it.
    """
    steps = [(git(one.folder, "merge-base", "HEAD", mine).decode().strip(), mine)]
    steps += [(commit.commit, f"{commit.commit}^") for commit in going]
    files = {path for start, coming in steps for path in find_files_a_merge_takes(one.folder, start, coming)}
    if files:
        raise SetupError(
            f"these are only in {one.folder}, Git has no copy, and another file would take their place: "
            f"{name_files(sorted(files))}. Ask where each one can go, and move it there. Nothing was changed."
        )


def insist_none_is_shared(one: TryOut, leaves_out: list[int], numbers: Numbers) -> None:
    """
    Each number has commits of its own, or it can't be said that it is out.
    """
    commit, others = find_shared(numbers, leaves_out)
    if not commit:
        return
    named = name_numbers(leaves_out)
    first = f"Take out {name_numbers(others)} too, or take" if others else "Take"
    said = git(one.folder, "log", "-1", "--no-show-signature", '--format=%h "%s"', commit.commit).decode().strip()
    raise SetupError(
        f"{named} can't be taken out like this, because this commit isn't for that alone: {said}. Nothing was "
        f"changed. {first} {say_by_hand(one, named)}"
    )


def say_by_hand(one: TryOut, named: str) -> str:
    return f'{named} out by hand in {one.folder}, in one commit with the message "Take out {named}".'


def take_out(one: TryOut, leaves_out: list[int], numbers: Numbers) -> None:
    """
    All of them in one commit, so that no number can be half gone.
    """
    # An open one has none, and two can have the same
    made = {commit.place: commit for number in leaves_out for commit in numbers.kept.get(number, [])}
    commits = [made[place] for place in sorted(made, reverse=True)]
    named = name_numbers(leaves_out)
    before = find_commit(one.folder, "HEAD")
    try:
        if commits:
            git(one.folder, *FOLLOWING, "revert", "--no-commit", *(commit.commit for commit in commits))
        git(one.folder, *FOLLOWING, "commit", "--quiet", "--allow-empty", "-m", f"Take out {named}")
    except (SetupError, KeyboardInterrupt) as problem:
        paths = split_names(git(one.folder, "diff", "--name-only", "--diff-filter=U", "-z"))
        git(one.folder, *FOLLOWING, "reset", "--quiet", "--hard", before)
        git(one.folder, *FOLLOWING, "revert", "--quit")
        if not paths:
            raise SetupError(f"{named} can't be taken out: {explain(problem)}. Nothing was changed.") from None
        raise SetupError(
            f"{named} can't be taken out like this, because a later commit changed the same lines of "
            f"{name_files(paths)}. Nothing was changed. Take out the number that did that too, or take "
            f"{say_by_hand(one, named)}"
        ) from None


# What it says


def tell_stage(root: Path, one: TryOut, numbers: Numbers, found: FoundStage, applies: bool) -> int:
    mine = found.mine
    if found.place:
        print(f"All that you keep of the try-out is in {found.place}.")
        tell_what_is_open(found)
        if found.stage is not Stage.IN_PROJECT:
            print("But no settings there remember where it began, and the way back needs that.")
            print(
                f"After the person's yes, this writes it in the try-out, to go into a branch once more: {KEEP} --apply"
            )
            return 0
        if found.place != name_branch(mine):
            print(f"It isn't in {name_branch(mine)} yet.")
            tell_how_to_catch_up(root, mine, found.place)
        print(f"Its folder and its branch can go: {COMMAND} remove")
        return 0
    if found.where:
        print(f"{start_sentence(found.where)}.")
        tell_what_is_open(found)
    if numbers.out:
        print(f"Taken out: {name_numbers([*numbers.out])}.")
    if found.progress.said and not (found.is_joined and found.progress.open):  # that was told above
        print(found.progress.said)
    if found.stage is Stage.WAITS_FOR_CHOICE:
        tell_conflicts(root, one)
        return int(applies)
    broken = find_broken_links(root, one, numbers)
    if broken:
        print(
            "These still name a note that went with what was taken out. Put them right in the try-out, and commit that:"
        )
        print_some(broken, "")
    if found.stage is Stage.CANNOT_TELL:  # since their newest work came in
        raise SetupError(found.why)
    if not found.is_first_choice and found.can_leave_out and numbers.kept:
        tell_numbers(root, numbers)
        print(f"To leave numbers out after all: {KEEP} --apply --except 2 4")
    if found.stage is Stage.PARTS_TAKEN_OUT:
        if not tell_newer_on_server(root, found):
            print(f"Then go on: {KEEP} --apply")
        return int(applies)
    if found.is_first_choice:
        tell_numbers(root, numbers)
        print(f"It goes into {name_branch(mine)}.")
        tell_what_comes_along(root, one, mine)
        tell_uncommitted(root)
        tell_files_in_the_way(root, mine, one.branch_ref)
        if tell_newer_on_server(root, found):
            return 0
        if found.progress.open and not found.is_joined:
            leave_out = say_how_to_leave_out(found.progress.open)
            less = f" To keep only what is done, after the person's yes: {leave_out}"
            print(f"home-setup goes on with what is open.{less if found.can_leave_out_what_is_open else ''}")
            return 0
        less = " To leave numbers out, add them, such as --except 2 4" if found.can_leave_out and numbers.kept else ""
        print(f"After the person's yes: {KEEP} --apply.{less}")
        return 0
    merge = find_last_merge(root, one)
    if merge:
        shared = find_shared_notes(root, *merge)
        if shared:
            print("Both sides changed these notes, and both changes are in now. Show the person this list:")
            print_some([name_note(path, first) for path, first in shared.items()], "")
    if git(root, "for-each-ref", f"refs/remotes/*/{one.branch}"):
        print(f"{one.branch} is on a Git server already, so a pull request can be open or merged there.")
        print("Look at that before anything else: git fetch, and then this again.")
    if tell_newer_on_server(root, found):
        return int(applies)
    if found.stage is Stage.NEWER_WORK:
        print(f"{name_branch(mine)} has newer commits that the try-out doesn't have. To bring them in: {KEEP} --apply")
        return int(applies)
    if found.stage is Stage.CORRECTED:
        print("But the settings don't have the latest corrections in the try-out yet, and the way back needs those.")
        print(f"To write them in: {KEEP} --apply")
        return 0
    tell_uncommitted(root)
    print(f"It is ready to go into {name_branch(mine)}, and isn't in it yet. Look at it once more, in {one.folder}:")
    print(f"  {OWN_COMMAND} check")
    tell_ways_in(root, one, mine)
    return 0


def tell_newer_on_server(root: Path, found: FoundStage) -> bool:
    """
    Comes before each next step. False when there is nothing newer, and then that step is what to say.
    """
    if not found.newer_work:
        return False
    print(found.newer_work)
    if tell_how_to_catch_up(root, found.mine, found.newer_place):
        print(f"After that: {KEEP}")
    return True


def tell_numbers(root: Path, numbers: Numbers) -> None:
    print("The setup is kept as a whole. The numbers of the clean-up:")
    for number, commits in numbers.kept.items():
        print(f"  {number}: {'. '.join(commit.said for commit in commits)}")
        for other, how in find_builders(root, number, numbers.kept).items():
            print(f"     {other} builds on it: {how}")


def tell_uncommitted(root: Path) -> None:
    changed = sorted(find_changed_files(root))
    if changed:
        print(f"No part of it, because it isn't committed in your own folder ({count_as(len(changed), 'file')}):")
        print_some(changed, "git status --short --untracked-files=all")


def tell_conflicts(root: Path, one: TryOut) -> None:
    """
    What Git can't join, as both sides have it.
    """
    conflicts = find_conflicts(one.folder)
    shared = find_shared_notes(root, find_commit(one.folder, "HEAD"), find_commit(one.folder, "MERGE_HEAD"))
    went = {first: path for path, first in shared.items()}
    if conflicts:
        print("Your newest work isn't in yet. Git can't join these, so the person chooses for each one:")
    else:
        print("Your newest work isn't in yet, and nothing is left to choose.")
    for one_more in conflicts:
        now = went.get(one_more.path, one_more.path)
        print(f"  - {name_note(now, one_more.path)}")
        print(f"      the try-out: {name_text(one_more.ours)}")
        print(f"      the person:  {name_text(one_more.theirs)}")
    open_ones = {one_more.path for one_more in conflicts}
    joined = [name_note(path, first) for path, first in shared.items() if not {path, first} & open_ones]
    if joined:
        print("Both sides changed these too, and Git joined them:")
        print_some(joined, "")
    print(f"Write each one as they chose, in {one.folder}. Then there: git add --all, and git commit --no-edit")
    print(f"After that, in your own folder: {KEEP}")


def find_broken_links(root: Path, one: TryOut, numbers: Numbers) -> list[str]:
    """
    A check doesn't see these, because they lead to a note that isn't there.
    """
    if not numbers.out:
        return []
    files = CommitFiles(root, one.branch_ref)
    links = find_links(files.own_notes)
    gone = find_placed([commit for commits in numbers.out.values() for commit in commits])
    never_made = read_planned_places(one.plan, numbers.out) - gone
    # A link that led nowhere before the try-out is no fault of what was left out
    before = find_links(CommitFiles(root, one.setup).own_notes) if never_made else {}
    return [
        f"{note} names {place}"
        for place in sorted((gone | never_made) - files.ids.keys())
        for note in sorted(links.get(place, set()) - (before.get(place, set()) if place in never_made else set()))
    ]


def name_note(path: str, first: str) -> str:
    return path if path == first else f"{path} (it was {first})"


def name_text(blob: str) -> str:
    return f"git show {blob}" if blob else "it isn't there"
