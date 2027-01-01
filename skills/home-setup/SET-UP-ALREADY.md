# A project that is set up already

You are here because `setup.done` is `true` in the settings. The person gets the same short treatment as in a new project: what
runs, one question about what is older, one about what is missing, one about the handoff that saves itself, one about a task
list beside the tickets, and then the extras that are new here, one at a time.

## 1. Look

Everything here only reads. `<the script>` is the one from step 1 of [SKILL.md](SKILL.md), because the copy in the project can
be older.

**A try-out comes first,** also when `mode` is `off`. Run `python3 <the script> try-out`. Does it name one? Then do "Pick it up
again" in [TRY-OUT.md](TRY-OUT.md) before the points below. When it says "in your project, not finished" or "going back isn't
ready yet", start that message with: "Setup was marked as done here, but your try-out isn't finished. Its separate folder is still
there, and your old notes can't come back in one go yet. That can still be put right." Come back here once it is removed, or they
decide later.

1. **The copy.** Run `python3 <the script> version`. The first line is your version, and the next one is about the copy in the
   project. "Is older" and "some of its files are gone" go under **what is older** in step 2. "Somebody changed it" gets a
   question of its own there. In all other cases the copy stays as it is, and there is nothing to ask about it.
2. **`mode`.** If it is `off`, say that nothing runs by itself because of that setting, and that `warn` turns it on again. Leave
   out the rest of this step. Ask only about the copy, if step 2 has a question about it.
3. **Hooks in an older form.** Run `python3 <the script> hooks`. Each line that starts with "would renew" is a hook of your tool
   that is older than the script would write today. It goes under **what is older** too. If the copy "is newer" than your
   script, it knows better: use the lines of `python3 .home-keeper/home_keeper.py hooks`.
4. **What is missing.** Run `python3 <the script> check`. Under "the hooks of what is switched on", it names each switch
   without its hook, and what else it lists breaks a rule.
5. **The commit check.** Look in the hook files from step 1 of [SKILL.md](SKILL.md). Git doesn't copy them, so without a hook
   manager they are missing on every new computer.
6. **The private names.** With `rules.names` on, look whether this computer has the list, the way
   [PRIVATE-NAMES.md](PRIVATE-NAMES.md) says.
7. **The skills.** Run `python3 <the script> skills`. If it prints a line under "to put right", read
   [SKILL-SETS.md](SKILL-SETS.md). That is all when they only came for that line.
8. **What is off, and what is new.** Run `python3 <the script> new`. What it calls "turned down" was asked about before. Working
   files that aren't in `working_files` belong with those. Only what it calls "new since this project was set up" was never
   answered. **Is `handoff.save_by_itself` in its line of switches?** Then the handoff is new here: do "Look" in
   [HANDOFF.md](HANDOFF.md). It is no extra. For the other switches, the table in [EXTRAS.md](EXTRAS.md) says which extra each
   belongs to. When it names no switch from that table, no extra is new here. A line with a number is a **new ability**: a skill
   can do something more here.
9. **Task lists beside the tickets.** With a tracker, as step 1 of [SKILL.md](SKILL.md) finds it, do "Look" in
   [TASK-LISTS.md](TASK-LISTS.md). A list that is in `working_files` counts too.

**Done when** no try-out waits for an answer, and each of the nine has one from something you saw, or `mode` is `off`.

## 2. Show it and ask

At most 300 words, and 150 more when the handoff is new here, in this order:

- "This project is set up." Then a table with What and When, in the words of step 2 of [SKILL.md](SKILL.md): only the rows that
  really run here, with the switch on and nothing missing. In Codex, the row of the rules says only "At each commit", because
  nothing there looks at a note when it is saved. In any other agent than those two, [OTHER-AGENT.md](OTHER-AGENT.md) has the
  words that differ. An extra that runs gets a row too.
- One line with what is off, and how to ask for it, such as "switch on private names". It is no question.
- What is older, a line for each, and one question for them all: **"Shall I renew what is older?"**
  - The copy, with both versions: "home-keeper itself: this project has version 3, and I have version 5. I try the new one here
    first, and your settings stay as they are." For a copy that says "from before there were versions", say that.
  - The hooks in an older form: in which file, and when each of them runs.
- Only if somebody changed the copy: "Somebody changed home-keeper itself in this project: `the files that it named`. A renewal
  takes those changes out. **Shall I replace them?**" Say the versions here. A yes to anything else leaves this copy alone.
- What is missing, a line for each: what it does, when, and that it is free. One question covers them all: **"Shall I switch on
  what is missing?"**
- Only if the handoff is new here: its paragraph and three points from step 2 of [SKILL.md](SKILL.md), with what "In the plan" in
  [HANDOFF.md](HANDOFF.md) adds, and **"Shall I switch this on?"** When the copy is older, say that this needs the newer one. A yes to
  the whole message covers it, and "without the handoff" leaves it out.
- With `rules.names` on and its list missing: the question from [PRIVATE-NAMES.md](PRIVATE-NAMES.md).
- If a note is over its limit: the plan from [CLEAN-UP.md](CLEAN-UP.md), with "Is this right?".
- With a task list beside the tickets: the offer from [TASK-LISTS.md](TASK-LISTS.md), word for word, as the last question.
- Only if an ability or an extra is new here, one heading for both: **"New since this project was set up"**.
  - The new abilities: each line with its number, and under them the line that says what to type, as `new` printed them. That line
    is the whole offer, and the person can answer it on any day.
  - The new extras: which ones, that they are off, that you ask about them one at a time after this, and that "no extras" skips
    them.

**No extra is new here,** so `new` named none among its new switches: the person said no to the extras before, and asking again
is nagging. Send no extra's message, and open no extra's file. With nothing else to ask, say so and stop.

**An extra is new here:** its own message comes after they answered this one. Only when nothing above is a question, end this
same reply with it, and follow [EXTRAS.md](EXTRAS.md).

When they ask for something that is off, an extra gets its message from [EXTRAS.md](EXTRAS.md) first, the handoff its paragraph
and points as above, private names their question, and working files the words of their row. Switch it on after a yes to that.
For an ability that was turned down, name the skill to type, which is in its line.

## 3. After the answer

**"No thanks" or "not now"** answers all of it, the extras too: change nothing, say so and stop. With a task list in your
message, "no thanks" is a no to that offer as well: do "After a no" in [TASK-LISTS.md](TASK-LISTS.md) first. "Not now" isn't one.

**A new ability is answered by the person alone.** Typing its skill is the yes. "skip new 1" as their whole message is the no,
and home-keeper writes it down and tells you. When they say either in other words, give them the words to type. After anything
else it stays open, so leave `setup.asked_up_to` and `setup.turned_down` as they are: a higher `asked_up_to` would hide what is
still open.

With a yes to anything, do all of this in one reply:

1. **A yes to renewing the copy:** run `python3 <the script> renew .`, and with a yes to replacing what somebody changed,
   `python3 <the script> renew . --replace-changed`. It changes only the copy. Pass on what it prints. If it fails or asks for a
   yes, the old copy is as it was: go on with the other points.
2. **A yes to what is missing:** write the switches that they said yes to into `.home-keeper/config.json`. If the commit check is
   missing, run `python3 .home-keeper/home_keeper.py install .`: started from the copy, it copies nothing, and adds Git's hooks. If
   it leaves somebody else's hook alone, do "Set it up" in [OTHER-HOOKS.md](OTHER-HOOKS.md). When the copy stayed older, it can stop at a
   switch that it doesn't know: take that switch out again, and say that it needs the newer copy.
3. For the working files, fill in `working_files` and `limits` the way [SETTINGS.md](SETTINGS.md) says. For names, do what
   [PRIVATE-NAMES.md](PRIVATE-NAMES.md) says to set up.
4. **The handoff, if it was new here.** With a yes, do "Switch it on" in [HANDOFF.md](HANDOFF.md). When the copy stayed older, it
   doesn't know the switch: leave the settings as they are, and say so. With a no or "without the handoff", set
   `handoff.save_by_itself` to `false`, so that setup doesn't ask again. Leave their other `handoff` settings as they are.
5. With a yes to the older hooks, to what is missing or to the handoff, do the hooks the way [HOOKS.md](HOOKS.md) says. The command adds those of
   everything that is on, and renews the older ones, both at once. So first set the switch of each thing that they turned down
   to `false`, and say that this counts for everybody on the project. If they want only one of the two, say that it does both,
   and run it only after a yes to that. The copy writes them in the form that it knows. So when an older copy stays, its older
   hooks stay too: say that.
6. A clean-up they said yes to: points 1 and 4 of "After the yes" in [CLEAN-UP.md](CLEAN-UP.md), and what you switched on goes on
   that same branch, in a commit after it.
7. Do what [TASK-LISTS.md](TASK-LISTS.md) says about their answer to its offer. After a yes, end this same reply with "Show the
   tickets". Without that yes, or once the list is settled, end it with the first question of "Old scripts, one at a time" in
   [HANDOFF.md](HANDOFF.md), if a script can stay quiet and that part lets you ask now. Once those are answered, or without
   any, end it with the message of the first extra that is new here. The person waits for that question, because you said that
   you would ask. Then follow [EXTRAS.md](EXTRAS.md) for the extras that are new here, and step 6 of [SKILL.md](SKILL.md). A no
   to an extra goes in the settings as `false`, so that setup doesn't ask about it again.

**Done when** `python3 <the script> version` and `hooks` name nothing older that they said yes to, `check` names no missing hook
that they said yes to, not both `handoff.save_by_itself` and `handoff.remind` are `true`, and your reply ends with the next
question: about the tickets, an old script, or from the file of the first extra that is new here. With none left, or after "no extras", it ends with step 6 of [SKILL.md](SKILL.md).

**The sweep or the review is on, and its hooks are missing:** somebody on the project switched it on, and that is no yes from
this person. Send its message from [EXTRAS.md](EXTRAS.md) before you add any hook.
