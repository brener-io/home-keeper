# Tasks

Do the next unticked item. Delete finished steps once the next one starts; git keeps them.

## First: use what exists, or build?

Build nothing new until this is settled. The owner would rather use a good tool than write one.

- [ ] Compare `docs-cleaner` (`daymade/claude-code-skills`, MIT) with `home-repair` on the same throwaway repo
- [ ] Compare Repowise (`repowise-dev/repowise`, AGPL-3.0) with `home-architecture` on the same code: its `doc-drift`
      command and its generated docs
- [ ] Look for anything better known that stops new notes piling up when an agent saves or commits
- [ ] `/grill-with-docs` with the owner: which parts stay, and which are dropped for someone else's

## Step 1: three rules, in warn mode

- [x] The script, its tests and its docs
- [x] A pull request that tries it on one repo, in warn mode, deleting nothing
- [x] It runs on itself, in warn mode
- [ ] That pull request is reviewed and merged, and the save warning is seen in a live Claude Code session
- [ ] Two weeks of use: did files stay small, and did it get in the way?
- [ ] The owner decides: switch that repo to block mode, and which repo is next

## Step 2: put right what is already there

- [x] `list`, `home-repair` and `home-architecture`
- [ ] `home-repair` on one real repo, and what it got wrong is fixed
- [ ] `home-architecture` on one real system, and what it got wrong is fixed

## Needs the owner's yes before any work

- An automatic check that compares a repo's architecture page with what is really deployed, and fails if something is
  missing.
- A licence. Until then, all rights reserved.
