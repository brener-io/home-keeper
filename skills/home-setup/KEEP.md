# Keep the try-out

The person chose to keep all of it, or all of it except some numbers. The order is fixed, and the script reads from Git how far it
is. So begin with this look, and each later session too, from the person's own folder. Without a Git server, leave out `git fetch`
here and below:

```bash
git fetch; python3 <the script> try-out keep
```

It only looks. When `git fetch` fails, say that you can't see newer work on the server, and ask whether to wait or to go on
without it. To "look again" below is the second command by itself. `git fetch` comes along again in two places: with `--apply`, and
after you waited for somebody else, such as for a pull request. `<the script>` and `<folder>` are those of [TRY-OUT.md](TRY-OUT.md).

**In Codex,** read [IN-CODEX.md](IN-CODEX.md) now: it says which commands share one question for permission.

Five things need a yes of their own, each after you said what it does: bringing their branch up to date, making it ready, the
merge or the pull request, the removal, and the other questions of setup. Work that isn't the try-out's own needs one more.

## 1. Make it ready

**Some numbers stay out?** The first look names under each number which later ones build on it. Tell the person that before they
choose: "3 links to the note that 2 moved. Leave out both, or shall I put that link right?" The setup itself is kept or not as a
whole.

Then run it with the numbers that they named, or without `--except` for all of it:

```bash
git fetch && python3 <the script> try-out keep --apply --except 2 4
```

It takes those numbers out, writes in the settings what the way back needs, and brings the person's newest commits in. It
changes only the try-out. It ends with exit code 1 when it did its part and something has to be done before it can go on. What it can
say:

- **"Not all of it is done":** nothing was changed. Name the open numbers, and ask: "Shall I do these too, or keep only what is
  done?" To do them, go on in step 3 of [TRY-OUT.md](TRY-OUT.md). To keep only what is done, run the command that it printed.
- **A number can't be taken out like this:** nothing was changed. Tell the person which number touched the same lines or shares
  the commit, and ask which they want: leave that one out too, or you take this one out by hand, the way it says.
- **They want a number back after all:** was it still open when it was left out? Then do it now, by step 3 of
  [TRY-OUT.md](TRY-OUT.md), and run `--apply` again: its commit counts by itself. Otherwise `git revert --no-edit` the commit
  that says "Take out", in `<folder>`. What that commit deleted comes back, over a file that Git ignores in the same place: look
  for one first, and ask where it can go. Then run `--apply` again, with `--except` for the other numbers of that commit. Once
  their newest work came in, leave it: putting it back is then ordinary work, for after step 4.
- **A note still names one that went:** put that right in `<folder>`, commit it, and run `--apply` again without `--except`.
- **Git can't join a note:** for each one, show the person the part that differs, both ways, and ask which they want, or
  both. Where the try-out moved a part to another note, the person's change can belong there: look for that part in the notes of
  the try-out, and say so. Write what they chose, commit it the way it says, and look again.
- **Both sides changed these notes:** show that list as it is. It is no question. Look yourself whether a fact that the person
  changed is also in another note that the clean-up wrote, still in its old form, and name it if so.
- **Work that would come along:** ask about that by itself, first: "The try-out began on `feature`. Two unfinished commits of it
  would go into `main` too. Is that fine?" After a no, the person goes to the branch where that work belongs, and you look again
  from there. "Only before a pull request": leave it out when they merge here. The yes counts for the branch that the script names.
  Does a pull request go into another one? Then look yourself, with `git log <that branch>..<the branch of the try-out>`.
- **Files that are only in the person's own folder, or only in `<folder>`:** Git has no copy of them, and
  others would take their place. Ask where each one can go, move it there, and do the same step again.
- **Their work was merged into it by hand, and nobody can tell any more how the clean-up left a note:** say so, and ask before you
  take that merge out, the way it says. Settle the same lines again while you put the later commits back.
- **All of it is in a branch, or a part** ("Finish it" on the screen). Look at these in this order:
  1. **"Before all its steps were done":** name each open number with what it would do, and ask: "Shall I do these too, or
     finish it as it is?" To do them, go on in step 3 of [TRY-OUT.md](TRY-OUT.md) with the first one, and then come back here.
     "Nobody can tell if all of it is done": say why, name its commits, and ask whether to finish it as it is.
  2. **Settings in their own folder that aren't committed:** ask to commit those, or Git refuses the merge later.
  3. **It says that it is ready to go in:** only step 2 is left. Otherwise no settings there remember where it began: say that
     their old notes can't be put back in one go until this is done, and ask: "Shall I make it possible to put your old notes back
     later? That takes one more merge, and I ask you again before it." After the yes, run `--apply`, and go on with step 2. When it was
     merged as one new commit, or the settings changed since, Git can't join `.home-keeper/config.json`: settle that one yourself,
     with the text of the try-out plus what the person changed in it since.
- **The Git server has work that their branch doesn't have yet:** this comes before the choice of numbers and before `--apply`,
  because a pull request could conflict with that work. Ask: "Shall I bring `main` up to date first?" After the yes, run the command
  that it printed, in the person's own folder, and look again.
  - **Git refuses, because work that isn't committed is in the way:** nothing was changed. Name those files, and ask: "Shall I commit
    these first, or do you want to finish them, and I wait?" Then run the same step again.
  - **Git stops at a conflict:** let them choose for each file, as in "Git can't join a note", and commit it there.
  - **The pull request of the try-out is open:** the next point says when to do this.
  - **They say no:** then the try-out waits, or it goes into a new branch: after a yes, `git switch -c <name>` in their folder,
    and look again. Is it only an older version of what they rewrote themselves? See that in
    `git log <their branch>..<the branch on the server>`. Then ask if theirs may take its place there, which deletes the older
    one for everybody: `git push --force-with-lease <server> <their branch>`.
- **Your branch has newer commits:** run `--apply` once more. Is its pull request open? Then do that only when the person wants
  the newer work in it, and ask for a yes to send the branch again.
- **The settings don't have the latest corrections:** you committed one after it was ready. Run `--apply` once more before anything
  goes in. Without it, that correction counts as the person's own work, and stays when they want their old notes back.

**Done when** it says "It is ready to go into", and `check` in `<folder>` names nothing that the person hasn't seen. Put right what
it names, commit that in `<folder>`, and look again.

## 2. Into their branch

See how this project does that: its rules for agents, its contributing guide, and whether its last changes came in through pull
requests. Say which way that is, and ask for exactly that one:

- **A merge here:** "Shall I merge it into `main` now?" After the yes, run the command that it printed. Work that isn't
  committed stays as it is. When Git refuses because of such a file, name the file and wait.
- **A pull request:** "Shall I send the branch and open a pull request?" After the yes, make it the way the project does. Merging it is
  another yes. The branch can be on the server from an earlier session: look for its pull request there before you offer a way in,
  and ask the person when you can't see it. While it is open, the try-out waits, and nothing else of setup is done: say that
  starting setup again goes on from here, and stop. Any way of merging it is fine, also as one new commit: the script recognises that too.

**Is it in?** Look again, after a pull request with `git fetch`. When it isn't in the person's own branch yet, ask to bring that one
up to date. Right after the yes, look once more, and run the command that it prints then. **Done when** it says "All that you keep of
the try-out is in" with the person's own branch.

Was it merged, and does the script say that it isn't in? It says so whenever it isn't sure: after a conflict that was settled on
the server, when Git cut a line again that the try-out had put back, or when `.gitattributes` or a setting of Git joins notes in
another way than Git's own. Show the person what differs, with `git diff <their branch> <the branch of the try-out>`, before you
offer to merge again or to remove it. It doesn't notice what somebody took out of their branch again later.

Run both merge commands exactly as they are printed: they keep Git from writing over a file that it ignores.

## 3. Remove the folder

Do this before anything else changes in the project, because the script then still sees that all of it is in. Run
`python3 <the script> try-out remove`, show the list, and ask: "Shall I remove the separate folder and its branch?" The starting
point stays.

- **The list has no work that is nowhere else:** after the yes, run it with `--apply`.
- **It has:** say what that is, and ask about that by itself. Only a yes to that adds `--lose-changes`.
- **It starts with "going back isn't ready yet":** offer first to finish it, by step 1. A yes to removing it all the same is enough:
  each old note can still be put back by hand from the starting point.

Give the person the lines under "How to go back" as they are printed. Was there a line that starts with "No branch of
your own has the last commit"? Give them that one too, and say that its command works for a while only: Git deletes such a
commit some day. Delete your temporary files.

## 4. The other questions, and the hooks last

You are here too when a later session finds the settings in the person's own folder with `try_out.starting_commit` filled in and
`setup.done` not `true`. When a try-out is still there, do step 3 first. Is `setup.done` `true` already? Then do
[SET-UP-ALREADY.md](SET-UP-ALREADY.md) in place of the four points below.

1. Do step 1 of [SKILL.md](SKILL.md), without "Now, or try it first". The hook files that it names show whether the commit check
   is on. Git copies no hook with a merge, so expect it to be missing.
2. Send step 2, with the tree and the clean-up left out, because those are done. Say in one line that the notes and the settings are
   in, and that nothing runs by itself yet.
3. After the yes, do step 3 from its point 2 on. In the settings, keep what is there, `try_out` included, and set `setup.done` to
   `true`.
4. Go on with steps 4, 5 and 6.

**Done when** step 6 of [SKILL.md](SKILL.md) is done.
