# Clean up during setup

For a project where a note is over its limit, or long and about several things. The person sees one message and gives one
yes, for the setup and for this.

The work itself is `home-repair`'s: `<this skill's folder>/../home-repair/SKILL.md`. Read it now and follow it, with the
changes below. Everything it checks still counts, the fresh agent that looks for lost facts included.

## While you look

Do its steps 1 to 3 as part of step 1 of setup. They only read. Your fact list is a temporary file outside the project.

- **Which notes:** where it says every note, take only the notes that are over their limit, those that are split, and the
  notes that their parts would go into. So read each note from about 1,000 words too: one that isn't split and is within its
  limit stays out of the plan. The rest are for `home-repair` later. So is a task list beside the tickets, because the offer
  in [TASK-LISTS.md](TASK-LISTS.md) comes first. With no note to change, go on with setup and leave this page out.
- **A split in the plan of a try-out** is one step, with all its new notes, the front page too. They are in one
  folder, and none of them is a note that is there already and stays:
  `{"note": "docs/shop.md", "do": "split", "to": ["docs/shop/prices.md", "docs/shop/labels.md"]}`
  Does a new note get the place of an old one that moves or goes? Then do the step of that old one before the split.
- **How small:** aim for three quarters of the limit, so that there is room for new entries.
- **Open work** without a tracker goes in the list that setup shows for it, not in a new one.
- **A working file** keeps what is being worked on, what is next and what waits for the person. Finished entries go. A fact
  in one that still matters gets a home first.
- **Uncommitted changes, or not level with the remote:** do the setup without the clean-up. Say in your message which notes
  are too big and what has to happen first, and that `home-repair` cleans them up after that.

**Done when** each note that is over its limit or is split has a verdict, and every fact in it is on the fact list with a
home or a reason.

## What you show

Put this at the end of setup's message, right before "Is this right?":

1. The private list from its step 4, with its letters.
2. Its numbered plan and what it puts under that, for these notes only. Setup shows the setup part already.
3. That the clean-up and the setup go on a new branch, for the person to read and merge, and that the checks work for the
   whole project after that.

A plain yes covers every number, and your pick for each question. "All except 2" is a good answer too. A letter, and any
issue you would create, needs an answer of its own. Without one, that text stays in its note, under its old heading.

## After the yes

1. Do its step 5 for these notes, all on one branch.
2. Then do step 3 of setup on that same branch. Rules for agents that were closed because of their length are open now if
   the lines fit.
3. Commit the setup after the clean-up. The yes covered it. What an extra changes later is offered at the end
   of setup.
4. Do step 4 of setup, and `home-repair`'s step 6. Give its fresh agent the new notes first, and ask what is being worked
   on, what is next and what waits for the person. Only then give it the old ones. If it couldn't say, put that right.
   What it finds goes in one more commit. With no pull request, the `lost` lines go in the message of the commit that
   cuts.

**Done when** both steps' own lists are met, and every note in the plan is under its limit or was left alone by the person.
