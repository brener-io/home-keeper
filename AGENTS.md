# home-keeper

One script that other repos copy in, `home_keeper.py` with its folder `keeper`, and five skills in `skills/`.

## Rules

- **Small modules in folders by subject, one level, shared ones at the top.** `tests/` has the same folders.
- **Nothing to install: standard library only, Python 3.9.** It runs with the `python3` macOS ships. `home_keeper.py`
  only starts it, and keeps the words that Git hooks look for.
- **A module in `keeper/` does one job,** and its first line says which. A new one goes on the lists in
  `tests/test_borders.py`: at the top also in `OF_MODULES`, whose names no folder may take. `commands.py` decides
  nothing.
- **A change to the script raises `VERSION`** in `home_keeper.py`.
- **Four rules, five skills.** One more of either needs the owner's yes.
- **The skills propose, the person decides.** Nothing is moved, merged, cut or deleted before a yes, each time. Four
  exceptions:
  - A yes to `working_files` lets the agent take finished entries out of those files, without asking again, once a
    safe copy is in Git. home-check says which copy counts.
  - A yes to `setup.renew_copy` lets a newer version replace a project's copy by itself. It never commits.
  - `home-best` decides when the person asks it to, writes that down as the agent's, and makes small, safe changes.
  - `home-handoff` deletes by itself: a text that was never saved, a used handoff once it is replaced or after 14 days,
    and an unused one only after a question without an answer.
- **`README.md` and `docs/guide/` are for people.** Each fact has one page;
  `sed -n '/^| You want/,/^$/p' docs/guide/about.md` says which. Open only that one. Write how things work now.
  All are full: new text replaces old text.
- **Use a good tool before writing one.** Look in `docs/tools-checked.md`, then outside.
- **An old problem is never refused.** Every rule compares with the last commit.
- **Nothing about the repos that use it, nothing personal, and nothing that this project doesn't need goes in here**: no
  names, paths or examples. Ask if unsure.
- **It runs on itself.** The script is in `skills/home-repair/`. `home_keeper.py` in the root and in `.home-keeper/` stay
  links to it.
- No AI attribution in commits, PRs or docs.

## Python

Follow the `py-*` skills in `.agents/skills`. They come from `ashbrener/opinionated-python-lite`: change them there, then
run `npx skills update`. Python 3.9 apart, three things differ:

- No package as in `py-setup`: a start file beside its folder.
- Tests run the real script on a real, throwaway git repo.
- Three commands act without `--apply`, because nothing is lost: `remove` (the file is in Git, or a copy is kept first),
  `undo NUMBER` (never writes over a file) and `handoff quiet --undo FILE` (only our own lines go).

## Matt Pocock's skills

- **If a skill exists for a step, run that skill.** Where only the owner can start it, stop and ask them to type it.
- For a new idea or direction: `/mattpocock-skills:grill-with-docs`, `:to-spec`, `:to-tickets`, then
  `:implement` for each ticket. The owner answers the questions, not you.
- `tdd` for every change to the script, `writing-for-agents` for every change to a skill or to this file.
- `code-review` by a fresh agent before another repo installs a new version.
- `/mattpocock-skills:retro` at the end of a long session.

## Agent skills

### Issue tracker

Open work is in GitHub issues. Read `docs/agents/issue-tracker.md` to see what can start now,
and before you write a spec, ticket or pull request.

### Helpers

Sent to build one ticket, or sending somebody? Read `docs/agents/building-a-ticket.md` first.

### Domain docs

`docs/agents/domain.md` covers `GLOSSARY.md` and `docs/adr/`.

### Use

How many people use HomeKeeper? Read `docs/agents/usage-numbers.md`.

## Before a commit

```bash
uv run ruff format . && uv run ruff check . && uv run pyrefly check
uv run pytest tests/privacy/test_yes.py    # what tests your change
uv run --isolated --python /usr/bin/python3 pytest tests/privacy/test_yes.py
python3 .home-keeper/home_keeper.py check
```

## Before a pull request

Everything reaches `main` through a pull request, small things too. Opening one needs the owner's yes. Merge it yourself
once the required checks passed on exactly that commit and what a review rightly found is repaired: never past a failed
check, never with `--admin`.

Join all the work, then mark it ready. Then `Own machines` runs the checks and every test on
both Pythons, after each push. Other projects use those machines: push often only as a draft. Nothing
started? It's a draft, or conflicts with `main`. GitHub cancels a job that waited 24 hours: `gh run rerun <number>`.

`gh workflow run boxes.yml --ref <branch>` tests a branch, but the pull request ignores it.

**From an outsider?** Read it all, workflows and tests first, before you approve its tests and after each
push: they run on the owner's machines.
