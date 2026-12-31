"""
Where in a file a finding is, without its text.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Container
from functools import partial
from pathlib import Path
from typing import NamedTuple

from keeper.marks import read_secret
from keeper.wording import tidy

# A number written in groups is one word, however it is spaced: 06-12 34 and 0612 34
WORD = re.compile(r"\d(?:[ .()/-]{0,3}\d)*(?![^\W_])|[^\W_]+")
# A key or the number of a phone or an account says enough by itself
TELLS_ALL = re.compile(r"\d{9,}|(?=[^\W\d]*\d)(?=\d*[^\W\d])\w{8,}")
NEXT_TO = 4
ENOUGH = 0.75


class Clue(NamedTuple):
    """
    What makes a text the same as before after a small change: most of what was pointed at, and most of that with the
    words next to it. The words are fingerprints, in no order.
    """

    named: list[str]  # the names and numbers that the model pointed at, or all of its words when it has none
    around: list[str]
    size: int  # of the stretch that they are from, in words


class Spot(NamedTuple):
    at: int  # which word of the text it is
    line: int


def split_words(text: str) -> list[tuple[str, Spot]]:
    found: list[tuple[str, Spot]] = []
    for line, words in enumerate(tidy(text).splitlines()):
        found += [(word[0], Spot(len(found) + at, line)) for at, word in enumerate(WORD.finditer(words))]
    return found


def simplify_word(word: str) -> str:
    return re.sub(r"[ .()/-]", "", word).casefold()


def find_spots(text: str, mark: Callable[[str], str], wanted: Container[str]) -> dict[str, list[Spot]]:
    """
    Where the wanted words are in a text.
    """
    spots: dict[str, list[Spot]] = defaultdict(list)
    at = 0
    for line, words in enumerate(tidy(text).splitlines()):
        for word in WORD.findall(words):
            at += 1
            marked = mark(word)
            if marked in wanted:
                spots[marked].append(Spot(at, line))
    return spots


def find_stretch(clue: Clue, spots: dict[str, list[Spot]], share: float = ENOUGH) -> list[int]:
    """
    The lines with the part of the text that has the most of these words close together, when that is enough of them.
    """
    named, words = set(clue.named), {*clue.named, *clue.around}
    if len(named & spots.keys()) < share * len(named):
        return []
    hits = sorted((spot, word) for word in words for spot in spots.get(word, ()))
    widest = clue.size + max(2, clue.size // 3)
    seen: Counter[str] = Counter()
    first, best = 0, (0, 0)
    lines: list[int] = []
    for last, (spot, word) in enumerate(hits):
        seen[word] += 1
        while seen[hits[first][1]] > 1 or spot.at - hits[first][0].at >= widest:
            seen[hits[first][1]] -= 1
            first += 1
        there = {word for word, count in seen.items() if count}
        score = (len(there), hits[first][0].at - spot.at)
        if score > best and len(there) >= share * len(words) and len(there & named) >= share * len(named):
            best, lines = score, sorted({spot.line for spot, _ in hits[first : last + 1]})
    return lines


def find_lines_about(text: str, words: str) -> list[int]:
    """
    The numbers of the lines that a model pointed at, also when it didn't copy the words exactly.
    """
    line = find_line_with(text, words)
    if line:
        first = text.splitlines().index(line)
        return [*range(first, first + len(words.strip().splitlines()))]
    wanted = [simplify_word(word) for word, _ in split_words(words)]
    return find_stretch(Clue(wanted, [], len(wanted)), find_spots(text, simplify_word, wanted)) if wanted else []


def make_clues(text: str, words: str, mark: Callable[[str], str]) -> list[Clue]:
    """
    Only a few words of the text are kept, as fingerprints. None when it can't be told which ones matter.
    """
    lines = find_lines_about(text, words)
    there = [word for word, spot in split_words(text) if spot.line in lines]
    wanted = {simplify_word(word) for word, _ in split_words(words)}
    pointed_at = [at for at, word in enumerate(there) if simplify_word(word) in wanted] or [*range(len(there))]
    if not there:
        return []
    named = {simplify_word(there[at]) for at in pointed_at if re.search(r"\d", there[at]) or not there[at].islower()}
    named = named or {simplify_word(there[at]) for at in pointed_at}
    stretch = there[max(0, pointed_at[0] - NEXT_TO) : pointed_at[-1] + NEXT_TO + 1]
    around = {simplify_word(word) for word in stretch} - named
    clues = [Clue([mark(word)], [], 1) for word in sorted(named) if TELLS_ALL.fullmatch(word)]
    if len(named | around) > 1:  # one ordinary word is in too many texts
        clues.append(Clue(sorted(map(mark, named)), sorted(map(mark, around)), len(stretch)))
    return clues


def find_clues(root: Path, text: str, words: str) -> list[Clue]:
    try:
        return make_clues(text, words, partial(mark_word, read_secret(root)))
    except OSError:  # the secret can't be kept, so only the same lines are known again
        return []


def mark_word(secret: bytes, word: str) -> str:
    word = simplify_word(word)
    return hashlib.blake2b(word.encode(errors="surrogatepass"), key=secret, digest_size=5).hexdigest()


def find_line_with(text: str, words: str) -> str:
    def squeeze(part: str) -> str:
        return " ".join(part.split()).casefold()

    first = next(filter(None, map(squeeze, words.split("\n"))), "")
    return next((line for line in text.splitlines() if first and first in squeeze(line)), "")
