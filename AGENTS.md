# home-keeper

One script, `home_keeper.py`, that other repos copy in, and two skills in `skills/`. `README.md` says what they do;
`gh issue list` says what is next.

## Rules

- **One file, standard library only, Python 3.9.** Repos copy the script and run it with the `python3` macOS ships.
  `uv`, `ruff`, `pyrefly` and `pytest` are for working on it, never for running it.
- **Three rules, two skills.** One more of either needs the owner's yes. Skill names start with `home-`.
- **The skills propose, the person decides.** Nothing is moved, merged, cut or deleted before a yes.
- **An old problem is never refused.** Every rule compares with the last commit.
- **Nothing about the repos that use it goes in here**: no names, no paths, no examples taken from them.
- **It runs on itself.** The script is in `skills/home-repair/`. The ones in the root and in `.home-keeper/` are links to
  it. Keep them links, so there is one copy.
- No AI attribution in commits, PRs or docs.
- Only write down what this project needs. Leave out personal details and other projects, and ask if unsure.

## Python

Follow the `py-*` skills in `.agents/skills`. They come from `ashbrener/opinionated-python-lite`: change them there, then
run `npx skills update`. Two things differ here:

- The oldest Python is 3.9, not 3.12.
- Tests run the real script on a real, throwaway git repo.

## Matt Pocock's skills

From `mattpocock/skills`, for working on this repo:

- `/grill-with-docs` before a new idea or a change of direction. It asks the owner; never answer for them.
- `tdd` for every change to the script, `writing-for-agents` for every change to a skill or to this file.
- `code-review` by a fresh agent before another repo installs a new version.
- `/retro` at the end of a long session.

## Open work

Every plan, task and idea is a GitHub issue, closed when it is done. Keep them all there: this repo has no `TASKS.md`, plan
or spec file, even where your general rules ask for one. Leave an issue labelled `needs-owner` until the owner says yes.

## Before a commit

```bash
uv run ruff format . && uv run ruff check . && uv run pyrefly check && uv run pytest
uv run --isolated --python /usr/bin/python3 pytest   # the oldest Python
python3 .home-keeper/home_keeper.py check            # its own notes
```

There is no CI yet.
