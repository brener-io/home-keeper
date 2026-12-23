---
name: py-cli
description: Build a small Python command-line tool with argparse, clear exit codes and a safe dry run. Use when writing or changing a script or command that people, hooks or CI will run.
---

# Build a command-line tool

People, scripts and agents all run it, so its output and exit code are its interface. Changing either is a breaking
change.

## Shape

- `argparse`. Move to another library only when `argparse` is truly in the way.
- `main(argv: list[str] | None = None) -> int` reads the arguments, calls the code that does the work and returns the
  exit code. It holds no logic of its own.
- A package exposes it twice: `[project.scripts]` in `pyproject.toml`, and a `__main__.py` so `python -m <package>`
  works. A script ends with `if __name__ == "__main__":`. All three hand the result to `sys.exit`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | It worked, or there was nothing to do |
| 1 | It ran and found a problem, as a check does |
| 2 | It could not run: wrong arguments, missing file, bad settings (`argparse` uses 2 as well) |

Keep 1 and 2 apart, so a hook or CI can tell "your code is wrong" from "the tool is broken".

## Output

- Results go to stdout; problems go to stderr, starting with the tool's name.
- An error the user can fix is one line with no traceback, and says what to do next.
- Add `--json` once a program needs to read the output.

## Safety

- **A command that changes or deletes things only shows its plan until told `--apply`.**
- Running it twice does no harm.
- It never waits for typed input unless asked to: hooks and agents can't answer.
- Secrets come from the environment. Arguments show up in shell history and in process lists.
- Run other programs with a list and no shell: `subprocess.run(["git", "status"], check=True)`.

## Example

```python
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tidy_names.renames import FolderError, apply_renames, plan_renames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Give the files in a folder tidy names.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="rename the files; without it, only show the plan")
    args = parser.parse_args(argv)
    try:
        renames = plan_renames(args.folder)
        if args.apply:
            apply_renames(renames)
    except FolderError as problem:
        print(f"tidy-names: {problem}", file=sys.stderr)
        return 2
    for rename in renames:
        print(f"{rename.source.name} -> {rename.target.name}")
    return 1 if renames and not args.apply else 0
```

**Done when** `--help` explains the tool to someone who has never seen it, and tests cover exit codes 0, 1 and 2 by
running the real command.
