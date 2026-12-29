# home-keeper

One script that other repos copy in, `home_keeper.py` with its folder `keeper`, and five skills in `skills/`.

## Rules

- **One folder of small modules, with nothing to install: standard library only, Python 3.9.** Repos copy it and run it
  with the `python3` macOS ships. `home_keeper.py` only starts it, and keeps the words that Git hooks look for.
  `uv`, `ruff`, `pyrefly` and `pytest` are only for working on it.
- **A module in `keeper/` does one job,** and its first line says which. A new one goes on the lists in
  `tests/test_borders.py`. `commands.py` decides nothing itself.
- **A change to the script raises `VERSION`** in `home_keeper.py`. A test checks that.
- **Four rules, five skills.** One more of either needs the owner's yes. Skill names start with `home-`.
- **The skills propose, the person decides.** Nothing is moved, merged, cut or deleted before a yes, each time. Four
  exceptions:
  - A yes to `working_files` lets the agent take finished entries out of those files later, without asking again, once a
    safe copy is in Git. home-check says which copy counts.
  - A yes to `setup.renew_copy` lets a newer version replace a project's copy by itself. It never commits.
  - `home-best` decides when the person asks it to, writes that down as the agent's, and makes small, safe changes.
  - `home-handoff` deletes old handoffs by itself: a used one once it is replaced or after 14 days, and an unused one only
    when the person was asked and didn't answer.
- **`README.md` is for people.** Open only the chapter about what you change; `grep -n '^#' README.md` finds it. Write how
  things work now: Git keeps what changed when. It is at its word limit: new text replaces old.
- **Use a good tool before writing one.** Look in `docs/tools-checked.md`, then outside.
- **An old problem is never refused.** Every rule compares with the last commit.
- **Nothing about the repos that use it goes in here**: no names, paths or examples.
- **It runs on itself.** The script is in `skills/home-repair/`. `home_keeper.py` in the root and in `.home-keeper/` are
  links to it. Keep them links.
- No AI attribution in commits, PRs or docs.
- Only write down what this project needs. Leave out personal details and other projects, and ask if unsure.

## Python

Follow the `py-*` skills in `.agents/skills`. They come from `ashbrener/opinionated-python-lite`: change them there, then
run `npx skills update`. Four things differ here:

- The oldest Python is 3.9, not 3.12.
- No package as in `py-setup`: a start file with its folder beside it, inside a skill.
- Tests run the real script on a real, throwaway git repo.
- `remove` deletes without `--apply`: the file is in Git, or a copy is kept first.

## Matt Pocock's skills

From his plugin `mattpocock-skills`, which updates itself:

- **If a skill exists for a step, run that skill.** Where only the owner can start it, stop and ask them to type it.
- For a new idea or a change of direction: `/mattpocock-skills:grill-with-docs`, `:to-spec`, `:to-tickets`, then
  `:implement` for each ticket. The owner answers the questions, not you.
- `tdd` for every change to the script, `writing-for-agents` for every change to a skill or to this file.
- `code-review` by a fresh agent before another repo installs a new version.
- `/mattpocock-skills:retro` at the end of a long session.

`TASKS.md` holds the open work until all of it is in tickets or dropped. Then delete it.

## Agent skills

### Issue tracker

Specs and tickets are GitHub issues in this repo. See `docs/agents/issue-tracker.md`, also before you write a pull request.

### Helpers

Were you sent to build one ticket, or are you sending somebody? Read `docs/agents/building-a-ticket.md` first.

### Domain docs

One glossary, `GLOSSARY.md`, and decision records in `docs/adr/`. See `docs/agents/domain.md`.

## Before a commit

```bash
uv run ruff format . && uv run ruff check . && uv run pyrefly check
uv run pytest tests/test_yes.py                                          # each file that tests what you changed
uv run --isolated --python /usr/bin/python3 pytest tests/test_yes.py     # the same, on the oldest Python
python3 .home-keeper/home_keeper.py check                                # its own notes
```

## Before a pull request

Everything reaches `main` through a pull request, small things too, and each one needs the owner's yes.

Join all the work first, then mark it ready for review. From then on the workflow `Own machines` runs the
checks and every test on both Pythons, now and after each push. Other projects use those machines too, so keep it
a draft while you push often. Nothing started? It is a draft, or conflicts with `main`. GitHub cancels a job that
waited 24 hours: `gh run rerun <number>`.

By hand, for a branch: `gh workflow run boxes.yml --ref <branch>`. That run doesn't count for the pull request.
