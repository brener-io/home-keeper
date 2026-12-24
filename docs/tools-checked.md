# Existing tools, checked

Read at the source on 2026-12-24. **None of them has been run yet.** The verdicts are proposals: the owner hasn't agreed
to them.

No single tool found does all four jobs: stop new clutter, repair old clutter, describe the architecture, and work in any
repo with any agent.

## Proposed verdicts

| Piece | Verdict | Why |
| --- | --- | --- |
| `home_keeper.py` | Keep, frozen | Nothing found replaces it |
| `home-repair` | Keep, and add two ideas from `docs-cleaner` | Ours lists the whole repo and checks notes against the code. Theirs is better at proving nothing was lost. |
| One short architecture map | Keep | One place for people and agents to start |
| `home-architecture` | Keep, frozen until Repowise is tested | It finds sentences that are wrong though every link works |
| Repowise | Test first | It could do the routine checking |
| ripwire, lychee | Drop | Mostly overlap with Repowise's check |
| agnix | Drop for now | Mainly checks agent settings, a different problem |

## What each one does

- **`docs-cleaner`** (`daymade/claude-code-skills`, MIT, 8,187 words). Works on one topic at a time and asks before it
  deletes. Two ideas to take, in our own words:
  1. Before rewriting, write down every fact that matters. Afterwards, show where each one went. The easiest to lose are
     consequences, "this symptom means that cause", the order of steps, "only applies to X", and limits.
  2. Don't write down a value that can be worked out. Link to a fact's one home instead of copying it. Keep dated
     observations as they are.
- **Repowise** (`repowise-dev/repowise`, AGPL-3.0, Python 3.11+). `repowise doc-drift` finds dead paths, links, headings,
  commands and symbol names in hand-written docs, without AI. `doc-drift --check` needs no index. It also draws
  architecture and C4 views. By default `init` writes `CLAUDE.md` and `AGENTS.md`, adds hooks, adds an entry to the
  global Claude setup, and reports anonymous usage. `--no-prose` turns none of that off. Its command reference lists
  `--no-editor-setup`, `--no-claude-md`, `--no-agents`, `--no-hook` and `--no-distill-hook` for the rest, and
  `REPOWISE_TELEMETRY_DISABLED=1` for usage reports.
- **ripwire** (`redhat-et/ripwire`, Apache-2.0). Offline. Has `--doc-drift`. Installing it for Claude Code adds a
  session-start hook unless turned off.
- **agnix** (`agent-sh/agnix`, Apache-2.0). Warns when an instruction file passes 200 lines, and about broken links.
  Its usage reporting is off by default.
- **ECC** (`affaan-m/ECC`, MIT). A save hook warns about scratch names such as `NOTES.md` and never blocks.
  `docs-governance` lists unlinked notes, only inside `docs/`, and is run by hand.
- **Commit hooks that cap file size.** Matt Pocock posted a prompt for one, and others have extended it to compare with
  the last commit, as ours does. None of those read checks where notes go or whether they are linked.

Not checked closely: mex, dox, deepwiki-open.

## The Repowise test

Needs the owner's yes, because it downloads software.

1. Copy one real repo whose architecture page has already been compared with its code by hand, so the answers are known.
2. Install Repowise in a throwaway environment, with the extras above turned off. Run it only on the copy.
3. Count the known mistakes it finds, the ones it misses, and its false alarms.
4. Look at the architecture views it draws without AI. Could they replace any part of our page?
