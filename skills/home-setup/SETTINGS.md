# What goes in the settings

Everything that `install` put in `.home-keeper/config.json` is right as it is, also a file name or a limit that you didn't
show. So only these change. In a project with a `STATUS.md`, no skill sets and a yes to the handoff, that is all of it:

```text
"working_files": ["STATUS.md"]
"limits": {"STATUS.md": 700, and then the ones that are there}
"handoff": {"save_by_itself": true, and then what is there}
"setup": {"done": true, "skill_sets": [], "asked_up_to": the version of the copy, and then what is there}
```

What goes in each one:

- `ignore`: add the skill sets' folders to the ones already there
- `root_allow`: add the root files you showed. Any other root file stays off the list, and is reported as an old problem.
- `rules`: `false` for a check they turned down: `on_save` when a note is saved, `on_commit` at each commit, `names` for
  private names
- `working_files`: the working files that the row in your table named, by their path, unless they turned that row down. If the
  table had no such row, leave it empty: the person doesn't know yet what the agent would do to those files.
- `limits`: a line for each working file, also if they turned that row down. Name its exact path, because that is how the sweep
  knows that open work belongs there. The number is the limit it has already, from a pattern for example, or else 700, and 400
  for a new `docs/ideas.md`. Put these lines first, because the first pattern that matches counts.
- `handoff`: what "Switch it on" in [HANDOFF.md](HANDOFF.md) says. After "without the handoff", leave it as it is.
- `setup`: the list from step 1 of [SKILL.md](SKILL.md) in `skill_sets`, and `"done": true`. If they turned down the row about
  skills, `"notice_skills": false` too. In `asked_up_to` goes the number after `VERSION =` in
  `.home-keeper/home_keeper.py`, so that later only what is newer gets offered. A copy below 17 doesn't know this setting:
  leave it out there. A `turned_down` that is there stays as it is: only the person's own "skip new 1" adds to it.
