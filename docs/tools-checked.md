# Existing tools, checked

Read at the source on 2026-12-24. **Only Repowise and `docs-cleaner` have been run.**

No single tool found does all four jobs: stop new clutter, repair old clutter, describe the architecture, and work in any
repo with any agent.

## Tool decisions

| Piece | Decision | Owner agreed | Why |
| --- | --- | --- | --- |
| The script: `home_keeper.py` and `keeper/` | Keep. A new part comes only from a spec that the owner agreed | 2026-12-25 | Nothing found replaces it |
| `home-repair` | Keep, and add two ideas from `docs-cleaner` | 2026-12-24 | Ours lists the whole repo and checks notes against the code. Theirs says more about proving nothing was lost. See [the comparison](#home-repair-and-docs-cleaner-compared). |
| Repowise | Drop: tested, and failed the pass mark | 2026-12-24 | See [the result](#the-result) |
| The architecture layout that `home-architecture` writes | Keep | 2026-12-24 | One place for people and agents to start. See [the reasons](#the-architecture-layout). |
| `home-architecture` | Keep, and change it to write that layout | 2026-12-24 | It finds sentences that are wrong though every link works |
| ripwire | Drop | 2026-12-24 | Can't tell whether a sentence is true, and that is where the known mistakes were |
| lychee | Drop | 2026-12-24 | The same, and it only checks links |
| agnix | Drop | 2026-12-24 | Mainly checks agent settings, a different problem |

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
- **ripwire** (`redhat-et/ripwire`, Apache-2.0). Offline, and mainly a code search tool for agents. `--doc-drift` checks
  file and line references, names from the code, and numbers a doc quotes from the code. It doesn't check links,
  headings or commands. Installing it for Claude Code adds a session-start hook unless turned off.
- **agnix** (`agent-sh/agnix`, Apache-2.0). Warns when an instruction file passes 200 lines, and about broken links.
  Its usage reporting is off by default.
- **ECC** (`affaan-m/ECC`, MIT). A save hook warns about scratch names such as `NOTES.md` and never blocks.
  `docs-governance` lists unlinked notes, only inside `docs/`, and is run by hand.
- **Commit hooks that cap file size.** Matt Pocock posted a prompt for one, and others have extended it to compare with
  the last commit, as ours does. None of those read checks where notes go or whether they are linked.

Not checked closely: mex, dox, deepwiki-open.

**For private names**, looked at on 2026-12-26. Only their manuals were read. Both are made for passwords and keys, and both
have to be installed on each computer, so the check stays in our own script:

- **git-secrets** (`awslabs/git-secrets`, Apache-2.0) checks files and commit messages. It prints the text it finds, and
  keeps exceptions as readable patterns in Git's settings or in a file inside the project, which would hold the name.
- **gitleaks** (`gitleaks/gitleaks`, MIT) can hide what it finds. Its exceptions are patterns in a settings file too, and
  its manual has no list that says which name is fine in which project.

**For text on its way to the Git server**, one web search on 2026-12-27, results only. It found guides to writing such a hook,
and hooks that stop passwords or dangerous commands, but none that reads the text of an issue or a comment. So this is in
our script too.

**For `home-best`**, looked at on 2026-12-26. Only search results and skill directories were read, and nothing was run. None
of them decides for somebody who can't judge the question and explains it in plain words, so that skill is our own:

- **Skills that write decision records**, such as the ones in `wshobson/agents`, `affaan-m/ECC` and `joelhooks/joelclaw`,
  and decision logs such as Packmind's, write down what people have decided already.
- **Salesforce's `/decide`** asks the person more questions, which doesn't help somebody who can't answer them.

**For the trial of the models**, looked at on 2026-12-27. Only its manual was read:

- **promptfoo** (`promptfoo/promptfoo`, MIT) runs examples against models, several times if asked, and can start a program
  such as `claude` or `codex`. It needs Node.js, and we would still write the examples, the start of each tool and the
  scoring of misses and false alarms. So `trials/models.py` is our own, with the examples and the scoring in
  `skills/home-setup/`.

**For the sweep**, one web search on 2026-12-27, results only. None of them asks whether a new file belongs in the project:

- **OpenRouter's guide to automatic code review** starts a review by another model in the background after each reply. It
  judges the quality of code, which the sweep leaves alone.
- **`jbaruch/coding-policy`** has a hook after each reply that looks for loose ends in Git, by fixed rules without a model.
- **Aikido's hooks** for Claude Code and Codex scan changed files for security problems.

So it is in our script, with the model that the person's agent has already.

**For the links on the front page and in the guide**, looked at on 2026-12-29, manuals only: lychee can check headings, but its
manual says nothing about pages that no link reaches, and it is a program to install on each computer. `soplinger/mdwarden` and
`AlperXDD/mdlinks` find such pages too, but they are weeks old, nearly unused, and the first has no licence. So the short test in
`tests/test_guide.py` is our own.

## The architecture layout

The owner shaped it on 2026-12-24. The `home-architecture` skill describes it. The reasons behind it:

- It adds no new folders to the root, however big the project.
- `ARCHITECTURE.md` gets a word limit of exactly its own length, so it is never added to. Tried on a throwaway repo: block
  mode refused an added sentence, with no new code. Warn mode only complains.
- The map and the pages have limits too, or the bloat moves there.
- The skill sets those limits in the repo it runs on, after a yes. They aren't default settings, because a repo with its own
  limits never picks up new defaults.

## The Repowise test

The owner agreed to this plan on 2026-12-24. The first `home-architecture` trial found 12 mistakes in one private repo's
docs. None was a dead path, link, heading or command, so Repowise's basic check can't be scored on them.

1. Clone that repo at the commit the trial used, so untracked files don't come along. Don't name it here.
2. Plant 10 mistakes in the clone: dead paths, links, headings and commands.
3. Install Repowise in a throwaway environment. Run only `doc-drift --check`, with usage reports off and the network
   blocked. It needs no `init`, so it adds no hooks and edits no files.
4. **It passes** if it finds at least 8 of the 10, and no more than one in five of its warnings is wrong.
5. Look at the real mistakes it finds. If there are none, lean towards not adding it, even if it passes.

### The result

Run on 2026-12-24 with version 0.65.0. **It failed on both counts.**

| | Needed | Got |
| --- | --- | --- |
| Planted mistakes found | 8 of 10 | 7 of 10 |
| Warnings that were wrong | 1 in 5 at most | 25 of 32 |

- **Found:** every dead link, every renamed heading, and dead paths to files.
- **Missed:** a dead path to a folder, and both dead commands. That repo has no `Makefile` or `package.json`, which may be
  why it said nothing about commands.
- **Wrong:** all 25 were in installed skills, which describe files a project might have. In the repo's own notes, no
  warning was wrong.
- **Real mistakes found: none.** A separate check of the links and paths in the repo's own notes found none either. The 12
  known mistakes were all in what the sentences said.

## `home-repair` and `docs-cleaner` compared

Run on 2026-12-24. A small repo was made up for it: 14 notes, 696 words, 22 facts worth keeping, and wrong claims planted
among them. Three fresh agents each cleaned up their own copy, with the plan treated as agreed. The session that made up
the repo also scored the results, by reading them against its list.

| | Notes | Words | Facts kept | Outdated notes left |
| --- | --- | --- | --- | --- |
| `docs-cleaner` | 10 | 677 | 22 of 22 | 2, in `docs/old/` |
| `home-repair` before the two ideas | 8 | 628 | 22 of 22 | 0 |
| `home-repair` with the two ideas | 8 | 602 | 22 of 22 | 0 |

- **The fact list wasn't shown to help.** The old version lost nothing either. Notes this short may be too easy to lose
  facts from. It did help on a real repo that same day: it caught a problem noted as still open, inside an old log that was
  about to be cut. So it stays.
- **Pointing at values did change the result.** The old version still copied the port, the number of tries and two time
  limits into the notes. The new one names the setting instead.
- One run each, so small differences mean little.
- The agents found four unclear spots in `home-repair`. They were fixed afterwards, and that wording hasn't been run.
