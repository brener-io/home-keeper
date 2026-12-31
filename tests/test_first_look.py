"""
The page of the first look: its example screen is drawn right, and its commands count every note and change nothing.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from conftest import Repo
from test_guide import FRONT_PAGE, GUIDE

FIRST_LOOK = GUIDE / "first-look.md"
EIGHTHS = " ▏▎▍▌▋▊▉█"  # a bar is made of these, and each stands for as many eighths as its place here
BAR = re.compile(f"[{EIGHTHS.strip()}]+")


@dataclass(frozen=True)
class Places:
    """
    Where the parts of one line of the screen begin. A bar that isn't there has no place.
    """

    steps: frozenset[int]  # how far each branch of a tree is from the last step of four letters
    left_bar: int | None
    right_bar: int | None


def read_blocks(page: Path, kind: str) -> list[str]:
    """
    The blocks of code of one kind, such as sh, without the lines around them.
    """
    return re.findall(rf"^```{kind}\n(.*?)^```", page.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)


def read_screen() -> list[str]:
    (screen,) = [block for block in read_blocks(FIRST_LOOK, "text") if "FIRST LOOK" in block]
    return screen.splitlines()


def find_middle(screen: list[str]) -> int:
    """
    The column where the right side starts.
    """
    return next(line.index("AFTER") for line in screen if line.startswith("NOW"))


def find_places(line: str, middle: int) -> Places:
    left, right = BAR.search(line[:middle]), BAR.search(line[middle:])
    return Places(
        steps=frozenset(branch.start() % 4 for branch in re.finditer("[├└│]", line)),
        left_bar=left.start() if left else None,
        right_bar=right.start() if right else None,
    )


def find_usual(columns: Iterable[int | None]) -> int:
    return Counter(column for column in columns if column is not None).most_common(1)[0][0]


def find_crooked(screen: list[str]) -> list[str]:
    """
    The lines of the trees where a branch or a bar isn't right below those of the other lines.
    """
    middle = find_middle(screen)
    places = {line: find_places(line, middle) for line in screen if "──" in line}
    left_bar = find_usual(place.left_bar for place in places.values())
    right_bar = find_usual(place.right_bar for place in places.values())
    return [
        line
        for line, place in places.items()
        if place.steps != {middle % 4}
        or place.left_bar not in (None, left_bar)
        or place.right_bar not in (None, right_bar)
    ]


def read_project(folder: Path) -> dict[str, tuple[bytes, int]]:
    """
    Each file with what is in it and when it was written, those of Git too.
    """
    files = [path for path in folder.rglob("*") if path.is_file()]
    return {str(path.relative_to(folder)): (path.read_bytes(), path.stat().st_mtime_ns) for path in files}


def count_notes(project: Repo, start: str) -> list[tuple[str, str]]:
    """
    What the command of the page that starts with this word says, with only the name of each note.
    """
    (command,) = [line for line in read_blocks(FIRST_LOOK, "sh") if line.startswith(f"{start} ")]
    before = read_project(project.path)
    done = project.run_line(command)
    assert done.returncode == 0, done.stderr
    assert read_project(project.path) == before
    return [(words, Path(name).name) for words, name in (line.split(maxsplit=1) for line in done.stdout.splitlines())]


def test_the_first_text_to_paste_on_the_front_page_is_the_one_of_the_first_look() -> None:
    assert read_blocks(FRONT_PAGE, "text")[0] == read_blocks(FIRST_LOOK, "text")[0]


def test_the_screen_is_narrow_and_shows_each_note_on_both_sides() -> None:
    screen = read_screen()
    assert {line: len(line) for line in screen if len(line) > 58} == {}
    middle = find_middle(screen)
    now, after = (
        {name.lower() for line in screen for name in re.findall(r"[\w-]+\.md|\d other notes", line[side])}
        for side in (slice(middle), slice(middle, None))
    )
    assert len(now) > 5
    assert now - after == set()


def test_each_line_of_the_screen_is_straight() -> None:
    assert find_crooked(read_screen()) == []


def test_a_line_that_is_one_step_off_is_seen() -> None:
    screen = read_screen()
    middle = find_middle(screen)
    for number, line in enumerate(screen):
        for side in (0, middle):
            if "──" in line[side:]:
                off = f"{line[:side]} {line[side:]}"
                assert find_crooked([*screen[:number], off, *screen[number + 1 :]]) == [off]


def test_each_bar_fits_its_number_with_four_blocks_for_the_longest_note() -> None:
    found = [re.search(rf"([\d,]+) ({BAR.pattern})", line) for line in read_screen()]
    bars = [(int(one[1].replace(",", "")), sum(EIGHTHS.index(part) for part in one[2])) for one in found if one]
    longest = max(words for words, _ in bars)
    assert (longest, 4 * 8) in bars
    assert [(words, bar) for words, bar in bars if abs(bar - words / longest * 32) > 0.5] == []


def test_the_command_for_git_counts_what_is_committed_and_what_is_not(bare_repo: Repo) -> None:
    bare_repo.write("docs/opening hours.md", "open " * 200)
    bare_repo.commit()
    bare_repo.write("not saved yet.mdx", "idea " * 400)
    bare_repo.write("bakery.py", "loaf " * 900)
    assert count_notes(bare_repo, "git") == [
        ("600", "total"),
        ("400", "not saved yet.mdx"),
        ("200", "opening hours.md"),
    ]


def test_the_command_without_git_counts_every_note_too(bare_repo: Repo, tmp_path: Path) -> None:
    folder = bare_repo.at(tmp_path / "loose")
    folder.write("docs/opening hours.md", "open " * 200)
    folder.write("ideas.mdx", "idea " * 400)
    folder.write("bakery.py", "loaf " * 900)
    assert count_notes(folder, "find") == [("600", "total"), ("400", "ideas.mdx"), ("200", "opening hours.md")]
