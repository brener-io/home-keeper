---
name: py-style
description: How Python code is written here - modules, imports, types, docstrings, errors and passing in dependencies. Use when writing, changing or reviewing Python code.
---

# Write Python

Settle formatting by running `uv run ruff format .`. The rules below are what `ruff` cannot decide for you, or explain
why it complains.

## Modules

- **One concern per module, named after it.** `parity_check.py` says what is inside; `utils.py` and `helpers.py` do not.
- **Split on a second concern, not on length.** A long file about one thing is fine.
- **Group modules in folders by subject** once one folder holds more than about fifteen. A prefix that names share is a
  folder already: `invoice_send.py` and `invoice_print.py` become `invoice/send.py` and `invoice/print.py`. One level is
  usually enough. What every subject uses stays at the top, and `tests/` gets the same folders.
  Test files keep names that differ, because pytest stumbles over two called `test_send.py`.
- **Extract a helper at the third use.** One use: keep it beside its caller. Two: repeat it. Three: give it a module
  named after what it does.
- If two modules import each other, the split is wrong. Move what they share into a third.

## Imports

- At the top of the file and absolute: `from tidy_names.names import tidy`. Relative imports belong only in an
  `__init__.py` that gathers a package's public names.
- An import inside a function is for a slow or optional library. Say why in a comment on that line, next to
  `# noqa: PLC0415`.

## Types

- Annotate every parameter and return, tests included. Use `list[str]` and `str | None`.
- **Give data that travels together a name.** A frozen dataclass beats a dict or a tuple of three.
- Check data from outside (a file, a request, a user) once, where it enters. Past that point trust the types.
- When `pyrefly` complains, change the code. A `# type: ignore` names the error code and says why.

## Docstrings and comments

- A docstring opens and closes on its own lines, even when it holds one sentence.
- Write one when the name and types leave something unsaid. `load_config(path: Path) -> Config` needs none.
- Comments say why. Keep the ones already there while they are still true.
- End a multi-line call or list with a trailing comma, so the next change is a one-line diff.

## Errors

- **One exception class for problems the user can fix**, raised where the problem is found, caught once at the edge
  (`main`, a request handler). Everything else is a bug and should crash with its traceback.
- Catch the narrowest exception, around the one line that raises it.
- The message says what is wrong and what to do about it, with the path or value involved.

## Dependencies between parts

- **Pass things in.** A function takes the folder, the client or the clock it needs. It does not fetch them from a
  global, so a test can hand it another.
- Work out what to do in one function and do it in another. The first is easy to test, and gives you a dry run.
- Keep modules free of state. Reading settings, opening files and connecting happen inside a function, not on import.

## Example

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class FolderError(Exception):
    """
    The folder can't be used as it is. The message says what to fix.
    """


@dataclass(frozen=True)
class Rename:
    source: Path
    target: Path


def plan_renames(folder: Path) -> list[Rename]:
    if not folder.is_dir():
        raise FolderError(f"{folder} is not a folder")
    return [Rename(path, path.with_name(path.name.lower())) for path in sorted(folder.iterdir())]


def apply_renames(renames: list[Rename]) -> None:
    for rename in renames:
        rename.source.rename(rename.target)
```

## Secrets

Read a secret from the environment, at the edge. Keep secrets and personal data out of logs, error messages and tests.
Leave `.env` files alone; when a new variable is needed, add its name to `.env.example`.
