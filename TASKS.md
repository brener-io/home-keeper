# Tasks

Do the next unticked item. Finished entries come out when the file is full; git keeps them.

## Next

The designs live in the issues, not here, and each ticket says what it waits for.

- [ ] [Issue 45](https://github.com/brener-io/home-keeper/issues/45), its last round: tickets 59 to 62, on the branch
      `round-3`. The script is split into modules since 2026-12-29. Now a project gets to renew its own copy.
- [ ] [Issue 65](https://github.com/brener-io/home-keeper/issues/65): try home-keeper on a branch first, with a way back. It
      needs tickets, and it is built after 59.
- [ ] [Ticket 43](https://github.com/brener-io/home-keeper/issues/43): the handoff is switched on here since 2026-12-28.
      After a few days of use, its figures go on the ticket, and then 43 and 32 can close.
- [ ] [Ticket 29](https://github.com/brener-io/home-keeper/issues/29): used here for a few days with everything on, then a
      fresh `code-review` of all of it. Only then does another project get it.
- [ ] [Ticket 28](https://github.com/brener-io/home-keeper/issues/28): Windows was never tried. Linux passes.
- [ ] [Issue 13](https://github.com/brener-io/home-keeper/issues/13) has to say what was decided on 2026-12-28: a yes for a note
      asks again for an issue; a new `fine_files` entry holds a commit; GPT 6.2 Sol keeps 84%; without Python a commit goes
      through and offers to install it. It closes after 28 and 29.

## Trying it on real repos

- [ ] The pull request that tries the three rules on one repo, in warn mode, is reviewed and merged, and the save warning is
      seen in a live Claude Code session
- [ ] Two weeks of use there: did files stay small, and did it get in the way?
- [ ] The owner decides: switch that repo to block mode, and which repo is next
- [ ] `home-repair` on the first repo. The owner picked the numbers on 2026-12-24, and the first pull request is open. Tick
      this when it is merged and nothing turned out to be missing.
- [ ] `home-repair` on the second repo: carry out its plan with the new version
- [ ] `home-architecture` on one real system, and what it got wrong is fixed
- [ ] The wording fixed after the first trials of `home-repair` and `home-architecture` hasn't been run. See if it is clear.
- [ ] One folder at a time, for a repo with hundreds of notes. Not designed: facts and links cross folders. Start with
      `/grill-with-docs`, after the second repo's first pull request is merged.
- [ ] [A regular check for notes that are no longer true](https://github.com/brener-io/home-keeper/issues/33). The owner
      asked for it on 2026-12-24. It waits until `home-repair` has worked on one real repo.

## Going public

The aim, agreed on 2026-12-25: the same reach as Matt Pocock's skills.

- [ ] Try the plugin in Claude Code. Only its validator has been run.
- [ ] Make the repo public, with a licence, when it is ready: after `home-repair` has worked on the second real repo and one
      more. Before that, read every file and the git history for anything private, and ask the owner which licence. Matt
      Pocock's skills use MIT.
- [ ] Before it is public: no pull requests on the owner's machines, or approval for each run from a fork. A fork can change
      the workflow file.

## Needs the owner's yes before any work

- From the retro of 2026-12-25: one script in the repo that runs every check, about 12 seconds, and a git hook that runs
  it before a push when code changed. A ready pull request runs them, but later.
- A fifth rule: warn when an area's code changes and its page doesn't. See how Repowise does it first.
- An automatic check that compares a repo's architecture page with what is really deployed, and fails if something is
  missing.
- Ideas with an issue of their own: [noticing a skipped skill](https://github.com/brener-io/home-keeper/issues/34),
  [too many tests](https://github.com/brener-io/home-keeper/issues/35) and
  [connectors that are never used](https://github.com/brener-io/home-keeper/issues/37).
