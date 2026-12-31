# Go on where a setup was

## After a shortening

The summary has the step and what the person answered. Check it against the project itself, which says how far you are:

| `.home-keeper/config.json` | You are at |
| --- | --- |
| Isn't there | Step 3 with a yes to the plan, and otherwise step 1 |
| There, `setup.done` isn't `true` | The first point of step 3 that isn't done |
| There, `setup.done` is `true` | Step 4, and then each question of step 5 that has no answer yet |

- **You were following another page,** such as `TRY-OUT.md`, `KEEP.md` or `SET-UP-ALREADY.md`: open that one, and go on at the
  part where you were. The table is not for you.
- **Open again** each page that your step names. What you read of it before is gone.
- **Look up again** what you don't know any more from step 1. That only reads.
- **An answer that the summary doesn't have word for word** is no yes: ask that question again.

## A new conversation finds settings that aren't finished

`setup.done` isn't `true`.

- **`try_out.starting_commit` is filled in:** a try-out was kept, and the hooks are still missing. Go on with step 4 of
  [KEEP.md](KEEP.md).
- **Any other case:** go on with step 1 of [SKILL.md](SKILL.md), after its question "Now, or try it first". Keep every setting
  the person has, `mode` included. Add a line under the table of step 2 for each of these:
  - `python3 <the script> version` says that the copy there is older, or that somebody changed it: say so, with both versions.
  - The settings have another `mode` already: what it does.
