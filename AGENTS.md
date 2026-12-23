# home-keeper

One script, `home_keeper.py`, that other repos copy in. `README.md` says what it does; `TASKS.md` says what is next.

## Rules

- **One file, standard library only, Python 3.9.** Repos copy the script and run it with the `python3` macOS ships.
  `uv`, `ruff` and `pytest` are for working on it, never for running it.
- **Three rules.** A fourth needs the owner's yes.
- **An old problem is never refused.** Every rule compares with the last commit.
- **Nothing about the repos that use it goes in here**: no names, no paths, no examples taken from them.
- No AI attribution in commits, PRs or docs.

## Python

- Imports at the top, absolute, sorted by `ruff`. Type annotations throughout.
- Docstrings open and close on their own lines. Trailing commas; several short lines over one long one.
- Tests are plain `pytest` functions with fixtures in `tests/conftest.py`. They run the real script on a real,
  throwaway git repo.

## Before a commit

`uv run ruff format . && uv run ruff check . && uv run pytest`, then the tests again on the oldest Python:
`uv run --isolated --python /usr/bin/python3 pytest`. There is no CI yet.
