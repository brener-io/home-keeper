"""
Score the small models on made-up files: what they miss, their false alarms, the time and the tokens.

Run it from the folder of this repo when a model is chosen or changed, or when the question to it changes:

  python3 -m trials.small_models

It asks real models, so it uses tokens and its answers vary. That is why it isn't one of the tests.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from home_keeper import SMALL_MODELS, Finding, NoAnswer, Tokens, ask_small_model, describe_new_files
from trials.examples import EXAMPLES, Example, Problem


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
        findings, tokens = ask_small_model(tool, text, seconds, model)
    except NoAnswer as reason:
        return Run(example, time.monotonic() - began, failure=str(reason))
    return Run(example, time.monotonic() - began, tuple(findings), tokens)


# The report


def describe(tool: str, model: str, runs: list[Run]) -> str:
    answered = [run for run in runs if not run.failure]
    groups = [[run for run in answered if run.example.kept_back is kept] for kept in (False, True)]
    rows = [
        ("Problems found", *(count_found(group) for group in groups)),
        ("Private ones found", *(count_found(group, "private") for group in groups)),
        ("Fine examples left alone", *(count_left_alone(group) for group in groups)),
        ("False alarms in all answers", *(str(sum(len(run.false_alarms) for run in group)) for group in groups)),
    ]
    lines = [f"## {tool} ({model})", "", "| | Tuned on | Kept back |", "| --- | --- | --- |"]
    lines += [f"| {name} | {tuned} | {kept} |" for name, tuned, kept in rows]
    lines += ["", f"No answer: {len(runs) - len(answered)} of {len(runs)}"]
    if answered:
        lines += describe_cost(answered)
    lines += describe_list("Missed", [(run, missed_words(p)) for run in answered for p in run.missed])
    lines += describe_list("False alarms", [(run, alarm_words(f)) for run in answered for f in run.false_alarms])
    lines += describe_list("No answer", [(run, run.failure) for run in runs if run.failure])
    return "\n".join(lines)


def count_found(runs: list[Run], kind: str = "") -> str:
    """
    With a kind, only the problems that have that as their one right name.
    """
    wanted = [(run, p) for run in runs for p in run.example.problems if not kind or p.kinds == (kind,)]
    return f"{sum(p not in run.missed for run, p in wanted)} of {len(wanted)}" if wanted else "-"


def count_left_alone(runs: list[Run]) -> str:
    fine = [run for run in runs if not run.example.problems]
    return f"{sum(not run.findings for run in fine)} of {len(fine)}" if fine else "-"


def describe_cost(answered: list[Run]) -> list[str]:
    times = [run.seconds for run in answered]
    used = [run.tokens for run in answered if run.tokens]
    middle = [f"{statistics.median(column):,.0f}" for column in zip(*used)]
    total = [f"{sum(column):,}" for column in zip(*used)]
    return [
        f"Time: {statistics.median(times):.1f} seconds in the middle, {max(times):.1f} at most",
        f"Tokens in the middle: {middle[0]} new, {middle[1]} cached, {middle[2]} out",
        f"Tokens in total: {total[0]} new, {total[1]} cached, {total[2]} out",
    ]


def missed_words(problem: Problem) -> str:
    return f"{' or '.join(problem.kinds)} in {problem.file}"


def alarm_words(finding: Finding) -> str:
    return f"{finding.kind} in {finding.file}"


def describe_list(title: str, found: list[tuple[Run, str]]) -> list[str]:
    """
    One line for each example, with how often it happened.
    """
    counts: dict[str, int] = {}
    for run, words in found:
        kept = ", kept back" if run.example.kept_back else ""
        line = f"- {run.example.name}{kept}: {words}"
        counts[line] = counts.get(line, 0) + 1
    return ["", f"{title}:", *(f"{line}, {count} times" for line, count in counts.items())] if counts else []


# The command


def choose(wanted: str, name: str) -> list[Example]:
    if name:
        return [example for example in EXAMPLES if example.name == name]
    return [example for example in EXAMPLES if wanted == "all" or example.kept_back == (wanted == "kept-back")]


def save(path: Path, tool: str, model: str, runs: list[Run]) -> None:
    with path.open("a", encoding="utf-8") as file:
        for run in runs:
            answer = {
                "tool": tool,
                "model": model,
                "example": run.example.name,
                "seconds": round(run.seconds, 2),
                "tokens": run.tokens,
                "failure": run.failure,
                "findings": [finding._asdict() for finding in run.findings],
            }
            file.write(json.dumps(answer) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", choices=SMALL_MODELS, help="only this one; both without it")
    parser.add_argument("--model", default="", help="try another model than the one in home_keeper.py; needs --tool")
    parser.add_argument("--runs", type=int, default=3, help="how often each example is asked (3)")
    parser.add_argument("--examples", choices=("all", "tuning", "kept-back"), default="all")
    parser.add_argument("--example", choices=[e.name for e in EXAMPLES], metavar="NAME", help="only this one")
    parser.add_argument("--at-once", type=int, default=3, help="how many are asked side by side (3)")
    parser.add_argument("--seconds", type=float, default=60, help="how long to wait for one answer (60)")
    parser.add_argument("--save", type=Path, metavar="FILE", help="add every answer to this file, one JSON line each")
    args = parser.parse_args(argv)
    if args.model and not args.tool:
        parser.error("--model needs --tool, to know which program starts it")
    if args.runs < 1 or args.at_once < 1:
        parser.error("--runs and --at-once must be at least 1")

    examples = choose(args.examples, args.example) * args.runs
    print(f"# Small models on made-up files\n\n{len(examples)} questions for each model, {args.runs} for each example")
    silent = 0
    for tool in [args.tool] if args.tool else SMALL_MODELS:
        model = args.model or SMALL_MODELS[tool]
        with ThreadPoolExecutor(args.at_once) as pool:
            runs = list(pool.map(partial(ask, tool, model, seconds=args.seconds), examples))
        if args.save:
            save(args.save, tool, model, runs)
        print(f"\n{describe(tool, model, runs)}", flush=True)
        silent += all(run.failure for run in runs)
    if silent:
        print("small-models: a model gave no answer at all, so it has no score", file=sys.stderr)
    return 2 if silent else 0


if __name__ == "__main__":
    sys.exit(main())
