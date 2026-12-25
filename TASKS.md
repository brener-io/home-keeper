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

## Next: home-check in three steps, with home-setup and home-best

The owner agreed the spec on 2026-12-25. It is [issue 13](https://github.com/ashbrener/home-keeper/issues/13), and the
design lives there, not here.

- [x] The spec is published
- [x] The tickets are published under it, 14 to 29. Each says what it waits for. 14, 15 and 16 can start now.
- [ ] `/implement` for each ticket, in a fresh session
- [ ] Used here for a few days, then a fresh `code-review`
- [ ] The owner tries it on one or two smaller projects before a big, busy one

## Needs the owner's yes before any work

- **From the retro of 2026-12-25**, best done before the first ticket:
  - One script in the repo that runs every check, about 12 seconds, and a git hook that runs it before a push when code
    changed. Today only the notes are checked automatically. The rest depends on the agent remembering.
  - In the same hook, a search for private names, with the list kept outside the repo. The agent did that search by hand
    14 times. It finds names only. Text that describes a project without naming it is for the sweep.
  - In `AGENTS.md`, drop the line that says setup comes first, because it is done.
- A fourth rule: warn when an area's code changes and its page doesn't. See how Repowise does first.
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
  skill, so it gets its own `/grill-with-docs`, once issue 13 is in tickets.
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
    It says so by itself, from time to time, when a piece of work has ended. The person shouldn't have to ask.
- An automatic check that compares a repo's architecture page with what is really deployed, and fails if something is
  missing.
- Cleaning up tests, an idea the owner raised on 2026-12-24. Agents add too many: tests of the language itself, flaky
  tests, tests of retired code, and tests that only check that deleted code stays deleted. Skills for this exist, so try one
  before writing one. Read at the source that day: `test-audit` in `paperclipai/paperclip`, `mblode/agent-skills` and
  `openclaw/openclaw`, all MIT. None mentions flaky tests. The owner ruled out the one in `garrytan/gstack`.
  A test that looks useless can be the only guard on something agreed. So measure time first, and only report. Recommended:
  no skill for it.
