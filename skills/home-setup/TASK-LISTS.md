# A task list beside the tickets

For a project that has a tracker and keeps a **task list** in a note as well. You offer to move what is open into tickets, and
then to remove the note. It takes two answers: one to the offer, and one to the tickets themselves.

## Look

A task list is a note that is mainly entries of work to do, or of ideas, and at least one of them is still open. Read each
working file, and each note whose name or first lines sound like one, such as `TODO.md` or `docs/backlog.md`. Leave out:

- a note that says where the work stands, also with a line or two about what comes next
- a plan or a design for one piece of work
- what a skill set or another tool writes, and tickets that are files
- each path in `setup.kept_lists` in the settings: the person was asked about that one, and keeps it

**Done when** you can name each task list, with how many of its entries are open, or know that there is none. With none, or
without a tracker, this file is finished: say nothing about it. Until the person's yes, a task list is a working file like any
other, in the row about those and in the settings.

**In the plan of a new setup,** add a line under the table for each task list: that it stays a working file for now, and that
you ask about it after this.

## Offer

One message for all the task lists together. If the person said already what they want with the list, such as "leave it", that
is their answer: skip the message. Send it word for word, with only the [square brackets] filled in:

```markdown
**[`TASKS.md`] is a list of open work, and this project has [GitHub issues] too. With two lists, one gets out of date.** I can
turn the [5] open entries into tickets and then remove [`TASKS.md`]. You see every ticket before I create any.

**Shall I write those tickets out for you?** With a no, [`TASKS.md`] stays as it is, and [I don't ask again].
```

Is the copy of home-keeper in the project older than your script? Then the last brackets hold "I can only remember that once
home-keeper is renewed here".

- **Yes:** go on with "Show the tickets". A yes counts for the lists that it names, or for all of them when it names none.
- **No,** such as "no thanks" or "leave it": do "After a no".
- **Anything else,** such as "not now", or an answer that leaves this question out: write nothing down. Say that the list stays,
  and that the next `home-setup` asks again.

## After a no

The list stays as it is. The settings remember the answer, also when the person said to leave everything as it is, because your
message told them so:

1. If they said yes to renewing the copy of home-keeper, do that first.
2. A copy that is still older than your script, or that somebody changed, may not know the setting. It would then refuse every
   commit. Search `.home-keeper/keeper` for `kept_lists`. If it isn't there, leave the settings alone and tell the person: "The
   home-keeper in this project is too old to remember that, so I ask again next time. A renewal solves that."
3. In all other cases, add the path to `setup.kept_lists` in `.home-keeper/config.json`, and say in one line that the settings
   remember it now, for everybody once they are committed.

If the list is over its limit, say that `home-repair` makes it shorter.

## Show the tickets

Run `git hash-object` on the list and write down what it prints: "Move it" needs that. Then read the whole list, and the tickets
that exist, closed ones too. Every entry gets one of these:

| The entry is | What happens |
| --- | --- |
| Open | A ticket, in the entry's own words. What isn't clear stays a question in it. |
| Open, and a ticket has it already | No second one. Name that ticket. |
| Finished | No ticket. It goes with the note, and Git keeps it. |
| Something else that still matters, such as a decision | No ticket. Name the note where it goes. |
| Not clear whether it is finished | A ticket, and under it in the message: "Is this finished? Then I leave it out." |

**Private text stays out of the tickets,** because more people may read those than the list. Step 2 of
`<this skill's folder>/../home-repair/SKILL.md` has the kinds to look for. Write the ticket without it, and give each one a letter
in the message, where you describe it and don't repeat it. It goes in only after a yes to its letter.

Then search the project for the note's name: links to it, and rules for agents that send work there. Those lines change too.

Show all of it in one message, and create nothing yet:

````markdown
These are the tickets I would create in [GitHub issues], where [everybody on the internet] can read them.

[I left this out, because it may be private. Name a letter to put it in:
A. Ticket 2: the name of a customer]

1. **[Title]**
   [The whole text of the ticket]
2. ...

No ticket for: [each other entry, in a few words, with its reason from the table].

Then [`TASKS.md`] goes, and Git's history keeps it. [I commit it first, because Git doesn't have all of it yet.] [`README.md` and
`AGENTS.md` name it, and I change those lines to: "..."]

**Shall I create these [5] tickets, and remove [`TASKS.md`] once they are all there?** Name a number to change it or leave it out.
````

If Git never had the list, somebody may have kept it out on purpose. Then say in that message that the commit shows the whole list
to everybody who can read the project.

- **Yes, to these tickets as they are:** go on with "Move it". The yes to the offer isn't this one.
- **A change, or a letter to put in:** show the changed tickets, and ask again.
- **One left out:** it is dropped only when they say so. Otherwise ask: drop it, or keep it in the list?
- **A no to all of them:** the same as a no to the offer.

## Move it

Somebody can add to the list while the person reads your message. So **compare** at two moments: run `git hash-object` on the list
again. When it prints something else than you wrote down, stop and leave the list whole. Read it again, show what is new the way
"Show the tickets" says, and go on after the answer.

1. Compare. Then commit the list by itself, if you said so.
2. Create the tickets the way `docs/agents/issue-tracker.md` says, or with the Git server's own tool, such as `gh`. Write down the
   number or the path of each.
3. List the tickets again, and check that every open entry is in one of them, or is one that the person keeps or dropped.
4. Put what still matters in the notes you named, and change the lines that name the list. If the person keeps an entry, change
   only the lines that send new work there. For rules for agents that are closed, as [RULES-FOR-AGENTS.md](RULES-FOR-AGENTS.md)
   explains, keep the line for the person.
5. Compare again, and go straight on with one of these:
   - **Nothing kept:** `git rm <the list>`. Git refuses that when the list has a change that isn't committed. Then compare once
     more, and never force it. Take the path out of `working_files`, `limits`, `root_allow`, `fine_files` and
     `setup.kept_lists` in `.home-keeper/config.json`. From then on, the sweep takes a new list like it for a stray one, and
     suggests a ticket.
   - **An entry kept:** the list stays, with that entry in it. Take out only the entries that have a ticket or a new place, are
     finished, or were dropped. Its settings stay too. Then do "After a no" for it.

**A ticket that can't be created** stops this at point 2: the list stays whole, and so do its settings. Say which entries have a
ticket now, which don't, and why. The next `home-setup` finds those tickets, and asks about the rest.

**Done when** each open entry is in a ticket that you saw in the tracker, or was dropped or kept by the person; the list is gone,
or holds only what they keep; no file names a list that is gone, except in a line you keep for the person; and
`python3 .home-keeper/home_keeper.py check` finds nothing new. Then name the tickets in one line, and go on where you came from.
