"""
What a yes looks like, and which files the person called fine.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.files import read_if_there, read_stamp
from keeper.git import find_main_folder, find_parents, has_a_commit, read_blobs
from keeper.marks import mark_lines, read_marked
from keeper.named_file import find_file
from keeper.person import explain_typing
from keeper.records import make_record
from keeper.settings import CONFIG, WORK, parse_config
from keeper.wording import AROUND_A_YES, QUOTES


def explain_yes(said: Iterable[object], project: str = "", thing: str = "") -> str:
    """
    How the person says that names are fine, or findings or files, when that is the thing. The project goes with it when
    the agent may be working in another one.
    """
    yes = write_yes(said, thing)
    return explain_typing(f"{yes} in {project}" if project else yes, yes, project)


def write_yes(said: Iterable[object], thing: str) -> str:
    named = [f'"{one}"' if re.search(r"[\s,]", str(one)) else str(one) for one in said]
    return " ".join(["fine", *([thing] if thing else []), *named])


FINDING = "finding"  # keeps the number of what the sweep found apart from a line of the list of names
YES = re.compile(  # the person's whole message
    rf"[{AROUND_A_YES}]*fine( {FINDING}s?)?((?:(?:[ ,]|and)+\d+)+)(?:[ ,]+in (.+))?[{AROUND_A_YES}]*", re.IGNORECASE
)
FILE = "file"  # and this a path, which every finding that isn't private has instead of a number
FILE_YES = re.compile(rf"[{AROUND_A_YES}]*fine {FILE}s?[ :]+(\S.*)", re.IGNORECASE)


class Yes(NamedTuple):
    said: list[Any]  # numbers: lines of the list of private names, or findings. For a file, its path
    project: str  # as it was typed, or empty when the person didn't say which
    thing: str  # FINDING or FILE, or empty for the names


def read_yes(message: str) -> Yes | None:
    """
    What the person's whole message says, as in "fine 2", "fine finding 2 in shed" or "fine file once.py". What comes
    from a helper or another session has more words around it.
    """
    named = FILE_YES.fullmatch(message.strip())
    if named:
        return Yes([named[1]], "", FILE)  # only a look at the files tells where a path ends
    said = YES.fullmatch(message)
    if not said:
        return None
    return Yes([int(number) for number in re.findall(r"\d+", said[2])], said[3] or "", FINDING if said[1] else "")


class Fine(NamedTuple):
    """
    That the person said it here, which an agent can't show for an entry that it wrote in the settings itself.
    """

    file: str
    text: str  # Git's id of what was in it
    marks: list[str]  # of its lines, because Git may never get that text
    is_ignored: bool  # by Git, so it isn't in the settings


ANY_FINE = Fine("", "", [], False)


def split_files(root: Path, yes: Yes) -> Yes:
    """
    Which files the person means, and the project when they added one. A path can have spaces, and the word "in".
    """
    if yes.thing != FILE:
        return yes
    words = str(yes.said[0])
    files = find_files(root, words)
    before, found, project = words.rpartition(" in ")
    if found and not all(find_file(root, file) for file in files):
        return Yes(find_files(root, before), project, FILE)
    return Yes(files, "", FILE)


def find_files(root: Path, said: str) -> list[str]:
    """
    The paths among these words, as Git writes them. One that isn't here stays as it was typed.
    """
    if find_file(root, said):
        return [find_file(root, said)]
    words = [quoted or plain for quoted, plain in re.findall(r'["“`]([^"”`]+)["”`]|([^\s,]+)', said)]
    return [find_file(root, word) or word.strip(QUOTES) for word in words if word != "and"]


def read_said_fine(root: Path) -> list[Fine]:
    """
    What the person called fine on this computer.
    """
    found = []
    for file in (find_main_folder(root) / WORK / "fine").glob("*.json"):
        with suppress(OSError, ValueError, TypeError):  # damaged, so it is as if nobody said it
            found.append(make_record(ANY_FINE, read_marked(root, file, dict)))
    return found


def find_fine_files(root: Path, config: dict[str, Any], paths: Iterable[str]) -> dict[str, bool]:
    """
    Those that the person called fine, and whether that still holds, because they didn't change a lot since. A file that
    isn't there any more passes it on to the one with its text.
    """
    paths = [path for path in paths if read_stamp(root / path)]
    here = read_said_fine(root) if paths else []
    if not (paths and (here or config["fine_files"])):
        return {}
    said = {(one.file, one.text): one.marks for one in here}
    committed = read_fine_files(root, "HEAD") if has_a_commit(root) else {}
    given = config["fine_files"].items()
    counts = {
        **{one.file: one.text for one in here if one.is_ignored},
        **{file: text for file, text in given if (file, text) in said or committed.get(file) == text},
    }
    texts = read_blobs(root, list(counts.values()), "")
    marks = {
        file: mark_lines(root, texts[text]) if text in texts else said.get((file, text), [])
        for file, text in counts.items()
    }
    gone = [file for file in counts if not read_stamp(root / file)]
    fine: dict[str, bool] = {}
    for path in paths:
        text = read_if_there(root / path)
        if text is None:
            continue
        now = mark_lines(root, text)
        if path in counts:
            fine[path] = not has_changed_a_lot(root, marks[path], now, config)
        elif any(not has_changed_a_lot(root, marks[file], now, config) for file in gone):
            fine[path] = True
    return fine


def read_fine_files(root: Path, version: str) -> dict[str, str]:
    """
    As they were in a commit, or as they are staged when that is empty.
    """
    text = read_blobs(root, [CONFIG], f"{version}:").get(CONFIG, "{}")
    try:
        return parse_config(text)["fine_files"]
    except SetupError:
        return {}


def find_unsaid(root: Path) -> list[str]:
    """
    The files that a commit calls fine, and that neither an older commit nor the person here did.
    """
    staged = read_fine_files(root, "")
    if not (staged and has_a_commit(root)):
        return []
    known = {entry for parent in find_parents(root) for entry in read_fine_files(root, parent).items()}
    known.update((one.file, one.text) for one in read_said_fine(root))
    return [file for file, text in staged.items() if (file, text) not in known]


def has_changed_a_lot(root: Path, before: list[str], now: list[str], config: dict[str, Any]) -> bool:
    """
    Seen from the text that the person said it about, so that small changes add up.
    """
    was, new = Counter(before), Counter(now)
    for lines in (was, new):
        del lines[mark_lines(root, "\n")[0]]
    changed = max(sum((was - new).values()), sum((new - was).values()))
    return 100 * changed >= config["sweep"]["ask_again_at_percent"] * max(sum(was.values()), 1)
