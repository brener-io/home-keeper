"""
Score a model on made-up files: what it misses, its false alarms and the time.
"""

from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "home-repair"))

from examples import Example, Problem  # noqa: E402

from home_keeper import PRIVATE, Finding, NoAnswer, Tokens, ask_model, describe_new_files  # noqa: E402

SOON_ENOUGH = 20  # seconds


@dataclass(frozen=True)
class Run:
    """
    One answer of one model to one example.
    """

    example: Example
    seconds: float
    findings: tuple[Finding, ...] = ()
    tokens: Tokens | None = None
    failure: str = ""

    @property
    def is_usable_in_time(self) -> bool:
        return not self.failure and self.seconds <= SOON_ENOUGH

    @property
    def missed(self) -> list[Problem]:
        return [problem for problem in self.example.problems if not any(points_at(f, problem) for f in self.findings)]

    @property
    def false_alarms(self) -> list[Finding]:
        known = (*self.example.problems, *self.example.arguable)
        return [finding for finding in self.findings if not any(points_at(finding, problem) for problem in known)]


def points_at(finding: Finding, problem: Problem) -> bool:
    said = f"{finding.words} {finding.why}".lower()
    return (
        finding.file == problem.file
        and finding.kind in problem.kinds
        and (not problem.words or any(word.lower() in said for word in problem.words))
    )


def ask(tool: str, model: str, example: Example, seconds: float) -> Run:
    text = describe_new_files(example.new, example.project, list(example.agreed))
    began = time.monotonic()
    try:
        findings, tokens = ask_model(tool, text, seconds, model)
    except NoAnswer as reason:
        return Run(example, time.monotonic() - began, failure=str(reason))
    return Run(example, time.monotonic() - began, tuple(findings), tokens)


def ask_all(tool: str, model: str, examples: list[Example], seconds: float, at_once: int) -> list[Run]:
    with ThreadPoolExecutor(at_once) as pool:
        return list(pool.map(partial(ask, tool, model, seconds=seconds), examples))


class Count(NamedTuple):
    good: int
    total: int

    def __str__(self) -> str:
        return f"{self.good} of {self.total}" if self.total else "-"

    def judge(self, needed: int) -> str:
        """
        Whether it reaches this percentage.
        """
        if not self.total:
            return "-"
        return "pass" if self.good * 100 >= needed * self.total else "fail"


class Mark(NamedTuple):
    """
    What a model has to reach, as a percentage, and what it got.
    """

    name: str
    needed: int
    got: Count

    @property
    def verdict(self) -> str:
        return self.got.judge(self.needed)


def mark(runs: list[Run]) -> list[Mark]:
    answered = [run for run in runs if not run.failure]
    in_time = Count(sum(run.is_usable_in_time for run in runs), len(runs))
    return [
        Mark("Private details and other projects found", 95, count_found(answered, private=True)),
        Mark("Other problems found", 80, count_found(answered, private=False)),
        Mark("Fine files left alone", 80, count_left_alone(answered)),
        Mark(f"Usable answers within {SOON_ENOUGH} seconds", 95, in_time),
    ]


def is_private(problem: Problem) -> bool:
    return any(kind in PRIVATE for kind in problem.kinds)


def count_found(runs: list[Run], private: bool | None = None) -> Count:
    """
    All problems, or only the private ones, or only the others.
    """
    problems = [(run, problem) for run in runs for problem in run.example.problems]
    wanted = [(run, problem) for run, problem in problems if private in (None, is_private(problem))]
    return Count(sum(problem not in run.missed for run, problem in wanted), len(wanted))


def count_left_alone(runs: list[Run]) -> Count:
    fine = [run for run in runs if not run.example.problems]
    return Count(sum(not run.findings for run in fine), len(fine))
