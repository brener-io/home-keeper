# Go on where a setup was

## After a shortening

The summary has the step and what the person answered. Check it against the project itself, which says how far you are:

| `.home-keeper/config.json` | You are at |
| --- | --- |
| Isn't there | With a yes to the plan: step 3. Without one: step 1. |
| There, `setup.done` isn't `true` | With a yes to the plan: the first point of step 3 that isn't done. Without one: step 1. |
| There, `setup.done` is `true` | Points 4 to 8 of step 3, because point 3 sets `done` before them: do each one that they agreed to and that isn't done. Then step 4. Then step 5: each yes that you haven't carried out yet, and each question without an answer. |

- **You were following another page,** such as `TRY-OUT.md`, `KEEP.md` or `SET-UP-ALREADY.md`: open that one, and go on at the
  part where you were. The table is not for you.
- **Open again** each page that your step names. What you read of it before is gone.
- **Look up again** what you don't know any more from step 1. That only reads.
- **An answer that the summary doesn't have word for word** is no yes: ask that question again.
- **The plan isn't in the summary:** then their yes doesn't say what it was for. Work out again what is still to do, show only
  that, and do it after a new yes. What is there already stays.

## A new conversation finds settings that aren't finished

`setup.done` isn't `true`. Those settings can have come in with a try-out that somebody joined with Git, so first run
`python3 <the script> try-out`. Then take the first of these that fits:

- **It names a try-out:** do "Pick it up again" in [TRY-OUT.md](TRY-OUT.md), before anything of a plain setup. Is it in the
  project already? Then start your message with that. When they keep nothing of it, or decide later while no branch has any of
  it, take the last point here.
- **`try_out.starting_commit` is filled in:** a try-out was kept, and the hooks are still missing. Go on with step 4 of
  [KEEP.md](KEEP.md).
- **Any other case:** a plain setup was stopped. Go on with step 1 of [SKILL.md](SKILL.md), after its question "Now, or try it
  first". Keep every setting the person has, `mode` included. Add a line under the table of step 2 for each of these:
  - `python3 <the script> version` says that the copy there is older, or that somebody changed it: say so, with both versions.
  - The settings have another `mode` already: what it does.
