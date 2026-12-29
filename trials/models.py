"""
Score the models on made-up files: what they miss, their false alarms, the time and the tokens.

Run it from the folder of this repo when a model is chosen or changed, or when the question to it changes:

  python3 -m trials.models

It asks real models, so it uses tokens and its answers vary. That is why it isn't one of the tests. With
--saved it scores the answers that --save kept, and asks nobody.
"""

from __future__ import annotations

import argparse
import io
import json
import statistics
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
sys.path[:0] = [str(SKILLS / "home-setup"), str(SKILLS / "home-repair")]

# home-setup brings these to other projects, so they are kept there.
from examples import EXAMPLES, Example  # noqa: E402
from keeper.everything import MODELS, Finding, Tokens  # noqa: E402
from try_model import Run, alarm_words, ask_all, count_found, count_left_alone, mark, missed_words  # noqa: E402

# The report


def describe(tool: str, model: str, runs: list[Run]) -> str:
    answered = [run for run in runs if not run.failure]
    groups = [[run for run in answered if run.example.kept_back is kept] for kept in (False, True)]
    rows = [
        ("Problems found", *(count_found(group) for group in groups)),
        ("Fine examples left alone", *(count_left_alone(group) for group in groups)),
        ("False alarms in all answers", *(sum(len(run.false_alarms) for run in group) for group in groups)),
    ]
    lines = [f"## {tool} ({model})", "", "| The agreed marks | Needed | Got | |", "| --- | --- | --- | --- |"]
    lines += [f"| {one.name} | {one.needed}% | {one.got} | {one.verdict} |" for one in mark(runs)]
    lines += ["", "| | Tuned on | Kept back |", "| --- | --- | --- |"]
    lines += [f"| {name} | {tuned} | {kept} |" for name, tuned, kept in rows]
    lines += ["", f"No answer: {len(runs) - len(answered)} of {len(runs)}"]
    if answered:
        lines += describe_cost(answered)
    lines += describe_list("Missed", [(run, missed_words(p)) for run in answered for p in run.missed])
    lines += describe_list("False alarms", [(run, alarm_words(f)) for run in answered for f in run.false_alarms])
    lines += describe_list("No answer", [(run, run.failure) for run in runs if run.failure])
    return "\n".join(lines)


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


def describe_list(title: str, found: list[tuple[Run, str]]) -> list[str]:
    """
    One line for each example, with how often it happened.
    """
    counts: dict[str, int] = {}
    for run, words in found:
        kept = ", kept back" if run.example.kept_back else ""
        line = f"- {run.example.name}{kept}: {words}"
        counts[line] = counts.get(line, 0) + 1
    return ["", f"{title}:", *(f"{line}, {count}x" for line, count in counts.items())] if counts else []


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


def load(path: Path) -> dict[tuple[str, str], list[Run]]:
    """
    The answers that were saved before, for each tool and model.
    """
    examples = {example.name: example for example in EXAMPLES}
    runs: dict[tuple[str, str], list[Run]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        kept = json.loads(line)
        findings = tuple(Finding(**finding) for finding in kept["findings"])
        tokens = Tokens(*kept["tokens"]) if kept["tokens"] else None
        run = Run(examples[kept["example"]], kept["seconds"], findings, tokens, kept["failure"])
        runs.setdefault((kept["tool"], kept["model"]), []).append(run)
    return runs


def ask_and_report(models: dict[str, str], examples: list[Example], args: argparse.Namespace) -> bool:
    """
    Whether each model gave at least one answer.
    """
    answered = True
    for tool, model in models.items():
        runs = ask_all(tool, model, examples, args.seconds, args.at_once)
        if args.save:
            save(args.save, tool, model, runs)
        print(f"\n{describe(tool, model, runs)}", flush=True)
        answered = answered and any(not run.failure for run in runs)
    return answered


def read_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", choices=MODELS, help="only this one; both without it")
    parser.add_argument("--model", default="", help="try another model than the one in home_keeper.py; needs --tool")
    parser.add_argument("--runs", type=int, default=3, help="how often each example is asked (3)")
    parser.add_argument("--examples", choices=("all", "tuning", "kept-back"), default="all")
    parser.add_argument("--example", choices=[e.name for e in EXAMPLES], metavar="NAME", help="only this one")
    parser.add_argument("--at-once", type=int, default=3, help="how many are asked side by side (3)")
    parser.add_argument("--seconds", type=float, default=60, help="how long to wait for one answer (60)")
    parser.add_argument("--save", type=Path, metavar="FILE", help="add every answer to this file, one JSON line each")
    parser.add_argument("--saved", type=Path, metavar="FILE", help="score the answers in this file, and ask no model")
    args = parser.parse_args(argv)
    if args.model and not args.tool:
        parser.error("--model needs --tool, to know which program starts it")
    if args.runs < 1 or args.at_once < 1:
        parser.error("--runs and --at-once must be at least 1")
    return args


def main(argv: list[str] | None = None) -> int:
    for output in (sys.stdout, sys.stderr):
        if isinstance(output, io.TextIOWrapper):
            output.reconfigure(encoding="utf-8")  # Windows has another one, which can't write every name
    args = read_arguments(argv)
    if args.saved:
        print("# Models on made-up files\n\nAnswers from earlier")
        for (tool, model), runs in load(args.saved).items():
            print(f"\n{describe(tool, model, runs)}")
        return 0
    examples = choose(args.examples, args.example) * args.runs
    print(f"# Models on made-up files\n\n{len(examples)} questions for each model, {args.runs} for each example")
    models = {tool: args.model or MODELS[tool] for tool in ([args.tool] if args.tool else MODELS)}
    if ask_and_report(models, examples, args):
        return 0
    print("trial: a model gave no answer at all, so it has no score", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
