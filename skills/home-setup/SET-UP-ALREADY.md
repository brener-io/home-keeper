# A project that is set up already

You are here because `setup.done` is `true` in the settings. The person gets the same short treatment as in a new project: what
runs, one question about what is missing, and then the extras that are new here, one at a time.

## 1. Look

Everything here only reads. `<the script>` is the one from step 1 of [SKILL.md](SKILL.md), because the copy in the project can
be older.

1. **`mode`.** If it is `off`, say that nothing runs by itself because of that setting, that `warn` turns it on again, and stop.
2. **What is missing.** Run `python3 <the script> check`. Under "the hooks of what is switched on", it names each switch
   without its hook, and what else it lists breaks a rule.
3. **The commit check.** Look in the hook files from step 1 of [SKILL.md](SKILL.md). Git doesn't copy them, so without a hook
   manager they are missing on every new computer.
4. **The private names.** With `rules.names` on, look whether this computer has the list, the way
   [PRIVATE-NAMES.md](PRIVATE-NAMES.md) says.
5. **The skills.** Run `python3 <the script> skills`. If it prints a line under "to put right", read
   [SKILL-SETS.md](SKILL-SETS.md). That is all when they only came for that line.
6. **The working files.** Does the project have some, while `working_files` is empty?
7. **The extras.** One is new here when one of its switches isn't in the settings: `handoff.pick_up`, `handoff.remind`,
   `sweep.after_reply`, `sweep.at_commit` or `review.before_push`. One that is there as `false` is off, and they may have said
   no to it before.

**Done when** each of the seven has an answer from something you saw.

## 2. Show it and ask

At most 300 words, in this order:

- "This project is set up." Then a table with What and When, in the words of step 2 of [SKILL.md](SKILL.md): only the rows that
  really run here, with the switch on and nothing missing. An extra that runs gets a row too.
- One line with what is off, and how to ask for it, such as "switch on the reminder".
- What is missing, a line for each: what it does, when, and that it is free. One question covers them all: **"Shall I switch on
  what is missing?"** Working files belong here too, in the words of their row, because a yes lets you take finished entries
  out without asking each time.
- With `rules.names` off, or its list missing: the question from [PRIVATE-NAMES.md](PRIVATE-NAMES.md).
- If a note is over its limit: the plan from [CLEAN-UP.md](CLEAN-UP.md), with "Is this right?".
- If an extra is new here: which ones, that they are off, that you ask about them one at a time after this, and that "no extras"
  skips them.

With nothing to ask, say so and stop. When they ask for an extra that is off, send its message from step 5 of
[SKILL.md](SKILL.md), and switch it on only after a yes to that.

## 3. After the answer

**"No thanks" or "not now"** answers all of it, the extras too: change nothing, say so and stop.

With a yes to anything, do all of this in one reply:

1. Run `python3 <the script> install .`. It renews the copy in the project and keeps the settings. If somebody else's hook is
   there, add the line it prints to that hook file. It adds no switches: write those that they said yes to into
   `.home-keeper/config.json` yourself.
2. For the working files, fill in `working_files` and `limits` the way step 3 of [SKILL.md](SKILL.md) says. For names, do what
   [PRIVATE-NAMES.md](PRIVATE-NAMES.md) says to set up.
3. Add the hooks the way [HOOKS.md](HOOKS.md) says. The command adds those of everything that is on. So first set the switch of
   each thing that they turned down to `false`, and say that this counts for everybody on the project.
4. A clean-up they said yes to: points 1 and 4 of "After the yes" in [CLEAN-UP.md](CLEAN-UP.md), and what you switched on goes on
   that same branch, in a commit after it.

**The sweep or the review is on, and its hooks are missing:** somebody on the project switched it on, and that is no yes from
this person. Send its message from step 5 of [SKILL.md](SKILL.md) before you add any hook.

**Then the extras,** also when nothing else was missing. Go on with step 5 of [SKILL.md](SKILL.md), only for the extras that are new here, and end with its step 6. A no to an extra
leaves the settings as they are.
