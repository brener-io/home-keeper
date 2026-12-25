# Tasks

Do the next unticked item. Delete finished steps once the next one starts; git keeps them.

## First: `home-repair`

Settled on 2026-12-24: nothing that exists replaces the script or the two skills.
[`docs/tools-checked.md`](docs/tools-checked.md) has what was found and the tool decisions. The owner would rather use a
good tool than write one, so look there, then outside, before building anything new.

- [x] Add the two `docs-cleaner` ideas to `home-repair`
- [x] Compare the two on the same made-up repo
- [x] See whether the fact list catches anything on a real repo. It did on 2026-12-24: a problem noted as still open,
      inside an old log that was about to be cut. It stays.

## Architecture: one map, then a page for each area

The owner shaped this layout on 2026-12-24. It adds no new folders to the root, however big the project:

```
ARCHITECTURE.md        one line pointing to docs/architecture/README.md, the way CLAUDE.md points to AGENTS.md
docs/architecture/
  README.md            the map: the areas, how they connect, rules for all
  billing.md           one page for each area
docs/adr/              why things were chosen
```

- **The root file is never added to.** Set its word limit to exactly its own length. Tried on a throwaway repo: block mode
  refused an added sentence, with no new code. Warn mode only complains.
- **The map and the pages need limits too**, or the bloat moves there. One pattern, `docs/architecture/*.md`, covers them.
- `AGENTS.md` needs its own line saying when to read an area's page. Agents don't load `ARCHITECTURE.md` by themselves.
- Each page starts with the code it covers, such as `Covers: src/billing/`. Split by what the system does, not by feature
  or spec. Each fact lives in one place. Old specs are clues, then history.

- [x] Change `home-architecture` to write this layout: the map first, then one area at a time, busiest first
- [x] Settle the default settings: they stay as they are. The skill sets the limits in the repo it runs on, after a yes,
      because a repo with its own limits never picks up new defaults.
- [x] Settle what the skill's first trial found unclear. Drawing the diagrams needs `mmdc`, and installing that needs a yes.
- [x] Try it on a made-up repo with three areas. On 2026-12-24 it put right all 5 mistakes planted in the old page, and all
      3 diagrams drew. Four unclear spots were fixed afterwards, and that wording hasn't been run.

## Step 1: three rules, in warn mode

- [x] The script, its tests and its docs
- [x] A pull request that tries it on one repo, in warn mode, deleting nothing
- [x] It runs on itself, in block mode since 2026-12-24, with both skills linked
- [ ] That pull request is reviewed and merged, and the save warning is seen in a live Claude Code session
- [ ] Two weeks of use: did files stay small, and did it get in the way?
- [ ] The owner decides: switch that repo to block mode, and which repo is next

## Step 2: put right what is already there

- [x] `list`, `home-repair` and `home-architecture`
- [x] `home-repair` on one real repo, as far as the plan. What was unclear is fixed, and that wording hasn't been run.
- [ ] The owner picks the numbers, and `home-repair` carries out that plan. Picked on 2026-12-24, and the first pull request
      is open. Tick this when it is merged and nothing turned out to be missing.
- [x] `home-repair` on a second real repo, as far as the plan. The owner ran it on 2026-12-24.
- [x] What that run showed was missing, agreed on 2026-12-24: ask about private or out-of-place text, offer batches, look
      for links from neighbouring repos, a fresh agent looks for lost facts, the lost facts go in the pull request, and
      `install` adds a line to `AGENTS.md`. Tried on a made-up repo: it found all 4 private things planted there, repeated
      none of them, and lost none of the planted warnings, reasons or open problems.
- [x] A fresh agent reviewed the script. It found 7 problems: 6 are fixed, with tests, and the last, that a renamed
      note counts as new, is written in the README.
- [ ] That plan is carried out on the second repo with the new version
- [ ] One folder at a time, for a repo with hundreds of notes. Not designed: facts and links cross folders. Start with
      `/grill-with-docs`, after the second repo's first pull request is merged.
- [ ] `home-architecture` on one real system, and what it got wrong is fixed

## Step 3: a regular check for notes that are no longer true

The owner asked for this on 2026-12-24, and thought monthly might be too rare. It waits until `home-repair` has worked on
one real repo. The checks on save and commit can't see a note going out of date when only the code changes.

- [ ] Try it on one repo: weekly, one job for the repo and not one for each session. It stops at once if nothing has changed
      since the last run. Otherwise it reads only the notes about code that changed, reports, and changes nothing.
- [ ] It also looks for private or out-of-place text in notes added since the last run, and asks
- [ ] Use scheduling that already exists, and settle where it runs: a cloud job would send a private repo's code off this
      machine, which needs its own yes
- [ ] After a month, ask the owner whether weekly is right

## Step 4: the same reach as Matt Pocock's skills

Agreed on 2026-12-25.

- [x] Codex settings for both skills, and `home-repair` tried in Codex on a made-up repo on 2026-12-25. It found all 4
      private things, repeated none, left the unanswered one alone and kept every planted fact.
- [x] Install steps for each agent, with both skills packaged as a plugin
- [ ] Try the plugin in Claude Code. Only its validator has been run.
- [ ] Make the repo public, with a licence, when it is ready: after `home-repair` has worked on the second real repo and one
      more. Before that, read every file and the git history for anything private, and ask the owner which licence. Matt's
      is MIT.

## Needs the owner's yes before any work

- A fourth rule: warn when an area's code changes and its page doesn't. See how Repowise does first.
- **The next three points are the first ideas.** Where they differ from what was agreed below, the agreed version wins.
- An optional second model that reads text just added to notes: does it belong, is it private, is it in the right place? Off
  until a repo turns it on, because the model sees the text. Quiet when all is well. The owner pointed out on 2026-12-25
  that checking only at commit is too late, since a note can sit there for hours and be built on. So run it when the agent
  finishes its turn, with the commit as a second chance.
  When home-keeper is set up, ask whether to turn it on, and offer only the tools found on that machine and signed in. Say
  which company would see the notes. Ideas from 2026-12-25, to settle in the design session: the second model only points,
  the main one checks, and anything private always goes to the person. Setup gives each model the person allows the same
  made-up examples, and suggests the cheapest model and effort that passes. It runs in the background, and a push waits
  for it.
- The same check for every other file an agent writes, asked for by the owner on 2026-12-25: code, helper scripts, settings
  and scratch files. Is it a one-off, should it be saved at all, and why is it there, above all in the home folder and not
  the repo? Settle it together with the second model, starting with `/grill-with-docs`.
- For the same design session, from the owner on 2026-12-25: recognise a task list by what is in it and suggest tickets where
  the repo has a tracker; ask the person when an agent adds its own exception; keep a file git doesn't have in a folder
  inside `.git` for a while before it is really deleted; and work on Windows and Linux, where nothing has been tried yet.
- **home-sweep, agreed by the owner on 2026-12-25** in `/grill-with-docs`. Next is `/to-spec`:
  - It asks six things: should the file exist, is it in the right place, is it private or about another project, is it
    written elsewhere already, is it a task list that should be tickets, did the agent give itself an exception?
  - It reads new files in full and text added to notes and settings. It skips edits to existing code.
  - It notices files the agent wrote outside the repo in that session. It never searches there, and skips temporary folders.
  - It only points. The agent fixes clear cases in files it just made. Private things and all other files go to the person.
  - It is in the same install and script as home-check, off until a repo turns it on. The freeze is lifted for this.
  - The three rules are to be called home-check in the README too.
  - It uses a small model from the company the person already uses. The settings can change it. Test it on made-up examples
    before relying on it.
  - It interrupts straight away only for something private, and keeps the rest for the person's next message. The owner
    said "yes, guess so", so look at this again once it has been used here.
  - It remembers when the person says a file is fine, in the settings file, and asks again only if the file changes a lot.
    The agent can't add an exception without asking. The script reads that file, so nothing depends on the agent reading it.
  - A cleaned-up file that git has no copy of is kept in `.home-keeper/local/` for 30 days. `git clean -fdx` empties it.
  - A commit waits if something private still needs the person's answer. That is the only time home-sweep stops anything.
  - Built for Mac, Windows and Linux, but the README names only those it was tested on.
  - It runs after the rules and doesn't repeat what they found. It never checks its own run, and there is a limit on how
    much it reads each time. The small models to test first are Haiku in Claude Code and GPT Luna in Codex.
- **A review of finished work**, for the same spec. The owner wants it to run by itself, not as a reminder: was it done the
  best way, and by the project's own rules?
  - It starts the review skill the project already uses, such as `code-review`, with fresh agents. We don't write one.
  - It runs before a push, once, if code changed since the last review. Not before a commit: commits are
    small, frequent and often half-finished. When the agent pushes, it reviews first. When a person pushes by hand, they
    only get a reminder.
  - Work may not be pushed for weeks, so it also runs once code has waited a day without a review, or about 500 changed
    lines have piled up, whichever is first. It looks for that at each commit and at the start of a session. Both numbers
    are first guesses, in the settings file, to be tuned by using it here. Never after every reply, because of the tokens.
  - The agent fixes clear breaches of written rules. Matters of judgement go to the person.
  - One name for all of it, home-check, in three steps, each with its own switch: rules, sweep, review. Where these notes say
    home-sweep, they mean the sweep.
  - Agreed, a fourth skill: a new, portable version of the owner's own "you decide" command, as a skill called `home-best`. Typed, it
    makes a decision the person can't judge. In the review it asks the one thing `code-review` doesn't: is there a clearly
    better way? "It's fine" is a good answer. Small safe changes are made, big ones are explained with a recommendation.
  - Each review marks where it got to, and the next starts there. If another skill has just reviewed the same work, such as
    `/implement`, it doesn't run again. Setup asks before turning it on, because it costs the most.
- **For the whole spec**, all from the owner on 2026-12-25:
  - It works with any skill set, not only the one used to build it. Repos that belong together each get their own install.
  - When it says a task list or a file of ideas doesn't belong, it also says where they should go: the tracker if there is
    one. If not, it asks the person before another file is added.
  - The README stays complete: everything that is installed, written and run, with Mermaid diagrams. Add the new parts.
  - Notice things automatically, but leave decisions to the person. Steps that need their answers stay typed.
  - Once built: try it on made-up files, use it on this repo for a few days, then a fresh `code-review` before any other
    repo gets it.
- **Details from the session record of 2026-12-25**, for the same spec. The owner agreed to these or saw them in the talk and
  didn't object; the spec shows them again:
  - A small model only points. The agent the person is talking to checks each point, but can't wave away a private one.
  - A finding goes to the session that wrote the file. If a person made the change by hand, it goes to them at the commit.
  - One sweep at a time, in the background. If the model is missing or fails, work goes on, with one line saying so.
  - Known gap, accepted: something private added to an old code file is missed.
  - Another company's model is possible in the settings, and the person is told who will see the text. Setup doesn't ask.
  - Agreed: if the person picks a different model, setup tries it on about ten made-up examples and tells them how many it
    missed. They can still use it.
  - A password or key is never copied into the 30-day folder. The person is told and decides.
  - Without a tracker, ideas go in one short list, `docs/ideas.md`, with a word limit. The README says so already.
  - Setup spots Spec-Kit and offers to leave its files alone. In block mode the rules refuse them today.
  - Setup mentions a missing skill only when an installed one needs it, never every skill that exists.
  - Setup shows the tree, then a table under it: when you do this, home-keeper does that, and what it costs. It is run
    again only when a skill set is added or removed.
  - Settings, as shown to the owner: `setup` holds `done` and `skill_sets`. `runs` holds a true or false for
    `check_when_saving`, `check_when_committing`, `sweep_after_reply`, `sweep_when_committing` and `notice_new_skills`.
    The review needs one too. An unknown key is an error today, so the script has to learn these.
  - Windows often has no command called `python3`, and the hooks use it.
  - While using it here, count what it caught, what it missed and how often it spoke up for nothing.
- **How it is tested**, agreed for the same spec: the real script on throwaway repos, as today, with a stand-in for the AI.
  The real small models get a separate trial. A fresh agent tries the skills on made-up projects.
- **The spec is drafted and shown to the owner on 2026-12-25, not published.** The draft is `spec-home-check-draft.md`, in
  the folder Claude Code keeps for this project outside the repo. Delete it once the issue exists. Agreed since: with the sweep on, a commit waits
  while it reads new text it hasn't seen. The owner is wary of slowing development down, so the agent added a time limit of
  20 seconds, after which the commit goes ahead with one line saying so. Measure the waiting in the first tickets.
- **The owner's goal**, 2026-12-25: install it, and the project gets tidy and stays tidy without telling the agent anything.
  Today the rules only stop a file growing, and `home-repair` has to be typed. Suggested in the draft, not agreed yet: setup
  offers the clean-up in the same visit, and that one yes also lets the agent move finished entries out of a working file
  when it reaches its limit, if git has a copy.
- **What home-keeper costs**, asked for by the owner on 2026-12-25, for the same spec: tokens per step and in total, and as a
  share of all the tokens used and of the context window, so nobody has to guess.
  - Exact for what the script starts itself, since `claude -p` and `codex exec` both report usage. It writes one line per run
    in `.home-keeper/local/`, and one command adds them up.
  - For skills a person types, Claude Code's `/usage` already shows a share per skill on paid plans. Don't rebuild that.
  - Keep cached tokens apart, since they cost far less. Mark every estimate as one. Never claim savings that weren't measured.
  - Count the turns it causes as well: waking the agent makes it read the whole conversation again.
- `/home-setup`, a third skill the owner agreed to on 2026-12-25, designed together with home-sweep:
  - It looks at how the project works and which skill sets it uses, such as Spec-Kit's `specs/` and `.specify/`, then shows
    one small tree of where notes will go and asks for a yes. Very little to read.
  - The owner wants one settings file in the repo to say whether setup was done and for which skill sets, and every home
    skill to look there first. Proposed: `.home-keeper/config.json`, which exists already. JSON, because Python 3.9 can't
    read YAML by itself.
  - Agreed: it shows the tree and asks "Is this right?" and "Do you want home-sweep?". It starts by warning only.
  - The owner wants it to say what will run by itself and when, and to let the person change that. Defaults suggested.
  - The settings file is in git; only a working folder beside it is ignored. Git hooks aren't in a clone, so "setup was
    done" has to be checked for the project and for this machine.
  - The owner wants a newly installed skill set to be noticed. Claude Code's docs list no event for that, so compare the
    skills in the repo with the settings file, at the start of a session and at each commit.
    Agreed: home-check does this, for added and removed skill sets, and only offers to update the setup.
  - Agreed: every home skill checks that setup was done, and offers to run it if not. A no carries on.
  - Agreed: each thing that runs by itself has its own true or false in the settings file, home-sweep after a reply and at
    a commit included. Anything on a timer, if ever added, starts off.
  - Agreed: it lists missing skills that the installed ones depend on, and installs one only after a yes.
  - It should also say when an installed skill needs one that is missing. It was true here: `tdd` points to
    `codebase-design`, added on 2026-12-25.
- A part of its own that notices when an agent does a step by hand that a skill exists for, such as writing `tasks.md`
  without Spec-Kit's tasks step. Asked for by the owner on 2026-12-25, too small for its own repo. Installing it adds the
  rule to the project's `AGENTS.md`. The session record shows which skills ran, not whether every step was followed.
  It would be another skill, so it gets its own `/grill-with-docs`.
- A handoff part, `home-handoff`, an idea from the owner on 2026-12-25: a wrapper around Matt Pocock's `handoff`.
  It reads his installed skill each time and adds only what differs, never a copy, so `npx skills update` brings his
  improvements. Setup installs his skill too.
  Recommended additions, only two: what the person has and hasn't said yes to, with the questions still waiting for them,
  and the line to paste. Try his alone on the same conversation first, and add only what it really misses.
  A hook writes the handoff just before a conversation is shortened, another gives it back straight after, and typing the
  skill also prints a line to paste into a new session. It goes in a working folder inside `.home-keeper/` that git
  ignores: one file per session, replaced each time, old ones cleared. Tested that day: a folder holding a `.gitignore`
  of `*` stays out of git and out of home-keeper's own check, but `git clean -fdx` deletes it and a new worktree starts
  without it. `npx skills add` only copies files, so turning on the hooks needs one install step. It would be another
  skill, so it gets its own `/grill-with-docs`, after home-sweep.
  Added by the owner on 2026-12-25. The aim is a sturdy handoff, not a memory system:
  - Start early, not only at the last moment. Proposed: a small model writes it in the background at about 75% of the way
    to the point where the conversation is shortened, and updates it as that gets closer. The last hook only tops it up,
    so if that fails there is still a recent one. Measure from that point, which can be well below the full window.
  - The last hook can fire well before the conversation is really shortened. Seen here three times on 2026-12-25, by
    9 to 13 minutes. The last time, six decisions in between were missing from it. Claude Code's record says its own summary was
    prepared ahead too. So top it up when it is given back, from the session record, and show the time it was written.
  - Update the one file in place, never append: old and new facts side by side contradict each other, and it only grows.
  - A length limit. It has to stay under 10,000 characters, or Claude Code hands over only a short preview. Seen here on
    2026-12-25 with a 13.6 KB one.
  - Used once. After it is given back it is marked as used, so no agent reads it again. Proposed: keep that one copy until
    the next replaces it, in case the session crashes.
  - Hooks are told the size of the window, not how full it is. The session record has the tokens used. Not tried in Codex.
  - "Safe to clear", asked for by the owner: people run endless sessions because they fear losing what was said. When a
    piece of work ends, compare the person's messages with the notes, spec and tickets, write down what is missing, check
    that everything is committed and pushed, list what still waits for the person, and only then say it is safe to clear.
- An automatic check that compares a repo's architecture page with what is really deployed, and fails if something is
  missing.
- Cleaning up tests, an idea the owner raised on 2026-12-24. Agents add too many: tests of the language itself, flaky
  tests, tests of retired code, and tests that only check that deleted code stays deleted. Skills for this exist, so try one
  before writing one. Read at the source that day: `test-audit` in `paperclipai/paperclip`, `mblode/agent-skills` and
  `openclaw/openclaw`, all MIT. None mentions flaky tests. The owner ruled out the one in `garrytan/gstack`.
  A test that looks useless can be the only guard on something agreed. So measure time first, and only report. Recommended: no third skill.
