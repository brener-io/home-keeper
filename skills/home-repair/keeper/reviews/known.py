"""
What is kept about the review of some code.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.files import open_work_folder, remove_old_files, write_whole
from keeper.git import find_places
from keeper.marks import read_marked
from keeper.settings import WORK

REVIEWS = f"{WORK}/reviews"
KEPT_REVIEWS = 90  # days
# What is known about some code. What is settled isn't asked about again.
ASKED = "asked"  # an agent was told to review it
DONE = "done"  # it did, with an agent that finished
SAID = "said"  # it says that it did, and nothing shows it
STARTED = "started"  # another skill started a review of it, and nothing shows yet that it was finished
SEEN = "seen"  # by a review that another skill started, and an agent finished
LEFT = "left"  # it was pushed without a review
BEGUN = "begun"  # it was there before the review was, in a project without a server
TOLD = "told"  # not about code: that some waits
SETTLED = (DONE, SAID, SEEN, LEFT, BEGUN)
SHOWN = (DONE, SEEN, LEFT, BEGUN)  # without the ones that only the agent's word stands for


class Review(NamedTuple):
    """
    What is known about some code. Its lines are kept as fingerprints, so that they are known again after a rebase, on
    another branch and in another worktree.
    """

    what: str
    when: float
    who: str  # the session, and the helper in it
    place: str  # the folder it was in
    tips: list[str]  # the last commit of each branch, or none when some of it wasn't committed yet
    lines: list[str]
    file: Path


def read_reviews(root: Path) -> list[Review]:
    found = []
    for place in find_places(root):
        for file in sorted((place / REVIEWS).glob("*.json")):
            with suppress(OSError, ValueError, TypeError):  # gone, damaged, or from another home-keeper
                found.append(Review(*read_marked(root, file, list), file=file))
    return found


def keep_review(root: Path, what: str, who: str = "", tips: Iterable[str] = (), lines: Iterable[str] = ()) -> bool:
    """
    False when it can't be kept, so that nobody is stopped over and over.
    """
    for place in find_places(root):
        with suppress(OSError):
            folder = open_work_folder(place) / "reviews"
            folder.mkdir(exist_ok=True)
            remove_old_files(folder, KEPT_REVIEWS, but=f'["{BEGUN}"')
            review = [what, time.time(), who, str(root.resolve()), list(tips), list(lines)]
            write_whole(folder / f"{time.time_ns()}.json", review)
            return True
    return False


def drop(reviews: Iterable[Review]) -> None:
    for review in reviews:
        with suppress(OSError):
            review.file.unlink()
