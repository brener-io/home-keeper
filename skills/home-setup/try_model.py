"""
Try another model for the sweep on ten made-up files, and say what it missed and which false alarms it gave.

Run it in the project's folder, with the tool and the model:

  python3 try_model.py claude haiku

It asks that model ten times, and only after the person's yes to it. Nothing of the project goes there.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "home-repair"))
sys.dont_write_bytecode = True  # the skills can be in the project, and nothing may be left there

from examples import EXAMPLES, Example, Problem  # noqa: E402
from keeper.errors import SetupError  # noqa: E402
from keeper.git import find_root  # noqa: E402
from keeper.model_use.ask import (  # noqa: E402
    MODELS,
    Finding,
    NoAnswer,
    Tokens,
    ask_model,
    describe_new_files,
)
from keeper.model_use.cost import add_up, record_run  # noqa: E402
from keeper.model_use.yes import check_yes  # noqa: E402
from keeper.privacy.findings import PRIVATE  # noqa: E402
from keeper.settings import CONFIG, Choice, load_config, read_choice  # noqa: E402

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


def missed_words(problem: Problem) -> str:
    return f"{' or '.join(problem.kinds)} in {problem.file}"


def alarm_words(finding: Finding) -> str:
    return f"{finding.kind} in {finding.file}"


# The command


# Short ones, and each kind of problem that weighs most. All of them take three times as long: python3 -m trials.models
TEN = (
    *("private-person", "private-password", "other-project-named", "other-results-unnamed"),
    *("one-off-script", "task-list", "copy-of-the-readme"),
    *("fine-code", "fine-note-with-names", "fine-made-up-people"),
)


def describe(choice: Choice, runs: list[Run]) -> str:
    answered = [run for run in runs if not run.failure]
    found = count_found(answered)
    missed = [missed_words(problem) for run in answered for problem in run.missed]
    alarms = [alarm_words(finding) for run in answered for finding in run.false_alarms]
    times = [run.seconds for run in answered]
    lines = [f"{choice} read {len(runs)} made-up examples."]
    lines += describe_words(f"Missed: {len(missed)} of {found.total} problems", missed)
    lines += describe_words(f"False alarms: {len(alarms)}", alarms)
    lines += describe_words(f"No answer: {len(runs) - len(answered)}", [run.failure for run in runs if run.failure])
    lines += [f"Time for one: {statistics.median(times):.0f} seconds in the middle, {max(times):.0f} at most."]
    lines += [
        "Ten examples say little: one answer changes these figures a lot, and a second try can give others. They show"
        " that the model works, and not how good it is."
    ]
    below = [f"{one.name.lower()}, {one.got}" for one in mark(runs) if one.verdict == "fail"]
    if below:
        lines += [
            f"Warning: this is less than home-keeper asks of a model: {'; '.join(below)}. In a trial this small, one"
            " mistake is enough for that. The person can still use the model."
        ]
    return "\n".join(lines)


def describe_words(title: str, words: list[str]) -> list[str]:
    return [f"{title}{':' if words else '.'}", *(f"  - {one}" for one in dict.fromkeys(words))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tool", choices=MODELS)
    parser.add_argument("model")
    args = parser.parse_args(argv)
    choice = read_choice(f"{args.tool} {args.model}")
    if not choice:
        parser.error(f"{args.model} is no name of a model")
    try:
        root = find_root(".")
        if not (root / CONFIG).is_file():
            raise SetupError("this project doesn't use home-keeper yet, so set it up first")
        seconds = load_config(root)["sweep"]["seconds"]
        check_yes(root, choice)
    except (SetupError, NoAnswer) as problem:
        print(f"home-keeper: {str(problem).rstrip('.')}.", file=sys.stderr)
        return 2
    runs = ask_all(*choice, [example for example in EXAMPLES if example.name in TEN], seconds, at_once=3)
    used = [run.tokens for run in runs if run.tokens]
    record_run(root, "trial", choice.tool, model=choice.model, tokens=add_up(used)._asdict() if used else None)
    if all(run.failure for run in runs):
        print(f"home-keeper: {choice} gave no answer at all: {runs[0].failure.rstrip('.')}.", file=sys.stderr)
        return 2
    print(describe(choice, runs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
