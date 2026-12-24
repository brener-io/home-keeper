# Tasks

Do the next unticked item. Delete finished steps once the next one starts; git keeps them.

## First: use what exists, or build?

Build nothing new until this is settled, the architecture changes below included. The owner would rather use a good tool
than write one. [`docs/tools-checked.md`](docs/tools-checked.md) has what was found and the tool decisions.

- [x] Look for anything better known that stops new notes piling up when an agent saves or commits: nothing found
- [x] `/grill-with-docs` with the owner: every tool decision agreed on 2026-12-24
- [ ] Allow `GLOSSARY.md` in the root by default: the script, its tests and the README. Agreed 2026-12-24.
- [ ] Test Repowise on a throwaway copy, as `docs/tools-checked.md` describes
- [ ] Add the two `docs-cleaner` ideas to `home-repair`, then compare the two on the same throwaway repo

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

To do:

- [ ] Change `home-architecture` to write this layout: the map first, then one area at a time, busiest first
- [ ] Decide what the default settings and the README say about it
- [ ] Settle what the skill's first trial found unclear: how to cite planned work; whether deploy-file comments count as a
      source; how to check that diagrams draw; whether diagrams count towards the word limit; where to show notes that
      disagree with each other; where detail goes when a long page is cut; where to report a missing safeguard; how much
      to read in a big repo

## Step 1: three rules, in warn mode

- [x] The script, its tests and its docs
- [x] A pull request that tries it on one repo, in warn mode, deleting nothing
- [x] It runs on itself, in block mode since 2026-12-24, with both skills linked
- [ ] That pull request is reviewed and merged, and the save warning is seen in a live Claude Code session
- [ ] Two weeks of use: did files stay small, and did it get in the way?
- [ ] The owner decides: switch that repo to block mode, and which repo is next

## Step 2: put right what is already there

- [x] `list`, `home-repair` and `home-architecture`
- [ ] `home-repair` on one real repo, and what it got wrong is fixed
- [ ] `home-architecture` on one real system, and what it got wrong is fixed

## Needs the owner's yes before any work

- A fourth rule: warn when an area's code changes and its page doesn't. See how Repowise does first.
- An automatic check that compares a repo's architecture page with what is really deployed, and fails if something is
  missing.
- A licence. Until then, all rights reserved.
