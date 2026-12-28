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
6. **What is off, and what is new.** Run `python3 <the script> hooks`. What it calls "switched off" was asked about before.
   Working files that aren't in `working_files` belong with those. Only what it calls "off, and new since this project was set
   up" was never asked, and the table in step 5 of [SKILL.md](SKILL.md) says which extra each of those belongs to. When it has
   no such line, no extra is new here.

**Done when** each of the six has an answer from something you saw.

## 2. Show it and ask

At most 300 words, in this order:

- "This project is set up." Then a table with What and When, in the words of step 2 of [SKILL.md](SKILL.md): only the rows that
  really run here, with the switch on and nothing missing. In Codex, the row of the rules says only "At each commit", because
  nothing there looks at a note when it is saved. An extra that runs gets a row too.
- One line with what is off, and how to ask for it, such as "switch on private names". It is no question.
- What is missing, a line for each: what it does, when, and that it is free. One question covers them all: **"Shall I switch on
  what is missing?"**
- With `rules.names` on and its list missing: the question from [PRIVATE-NAMES.md](PRIVATE-NAMES.md).
- If a note is over its limit: the plan from [CLEAN-UP.md](CLEAN-UP.md), with "Is this right?".
- Only if an extra is new here: which ones, that they are off, that you ask about them one at a time after this, and that "no
  extras" skips them.

**No extra is new here,** so `hooks` printed no line "off, and new since this project was set up": the person said no to the
extras before, and asking again is nagging. Send no extra's message, and open no extra's file. With nothing else to ask, say so
and stop.

**An extra is new here:** its own message comes after they answered this one. Only when nothing above is a question, end this same
reply with it, and follow step 5 of [SKILL.md](SKILL.md).

When they ask for something that is off, an extra gets its message from step 5 of [SKILL.md](SKILL.md) first, private names get
their question, and working files the words of their row. Switch it on after a yes to that.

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
5. End this same reply with the message of the first extra that is new here. The person waits for that question, because you
   said that you would ask. Then follow step 5 of [SKILL.md](SKILL.md) for the extras that are new here, and its step 6. A no to
   an extra goes in the settings as `false`, so that setup doesn't ask about it again.

**Done when** `check` names no missing hook, and your reply ends with the question from the file of the first extra that is new
here. Without one, or after "no extras", it ends with step 6 of [SKILL.md](SKILL.md).

**The sweep or the review is on, and its hooks are missing:** somebody on the project switched it on, and that is no yes from
this person. Send its message from step 5 of [SKILL.md](SKILL.md) before you add any hook.
