# About HomeKeeper

[Back to the front page](../../README.md)

An AI helper is a program that builds software with you, such as Claude Code or Codex. It remembers nothing from one conversation
to the next. So it depends on **notes**: text files in your project that say how things work, and what the rules are.

Helpers are quick to write notes, and nobody tidies up after them. This page says what goes wrong then, who made something against
it, and how you can help.

## Why it exists

After a few weeks of work with an AI helper, many projects look like this:

- **The rules are too long.** The file that your helper reads at the start of every conversation has grown to thousands of words,
  and your helper starts to miss some of them.
- **There are notes everywhere.** Plans, lists and summaries pile up, and nobody knows which one is still valid.
- **Some notes are wrong.** The program changed, and the note didn't.
- **Private things slip in.** Something that you mentioned once is now in the project, for everyone who can see it.

**Your helper believes what it reads.** It can't tell an old note from a new one. If a note says that people log in with a
password, and that changed long ago, it may well build the wrong thing. You then lose time finding out why.

HomeKeeper keeps those notes short, in their place and true: [how it works](how-it-works.md). The idea behind it is simple. Write
down little, keep it true, and put it where people will look.

## Who made this

I'm **[Ash Brener](https://github.com/ashbrener)**. For 25 years I've designed systems, among them planetary-scale platforms where hundreds of millions of people have had hundreds of billions of conversations. I built HomeKeeper because my AI helpers kept drowning in their own notes.

## What it costs to use, and what you may do with it

You pay nothing for HomeKeeper. It has the [MIT licence](../../LICENSE): you may use it, change it and pass it on, also in paid
work, as long as the text of that licence stays with it. It comes without any guarantee.

You do pay for your AI helper, and some parts of HomeKeeper use a bit of that: [what it costs](what-it-costs.md).

## Where it was tried

- **On a Mac:** in real conversations with Claude Code and Codex.
- **On Linux,** another system for computers: only its automatic tests ran, which are programs that check it, and they pass. No AI
  helper worked with it there yet.
- **On Windows:** nothing was tried yet.

## What comes next

What is planned, and what is only an idea, is in the [list of issues](https://github.com/brener-io/home-keeper/issues). An issue
is a message about one problem or one wish. You can add yours there, with a free account on that website, GitHub. Say what you
did, what you saw and what you expected. Leave out private things.

## Work on it yourself

You don't need this part to use HomeKeeper. It is for people who write software, so it uses their words.

### Start

1. Clone the project.
2. Run `python3 home_keeper.py install .` once, in the main folder. That adds the Git hooks, so each commit is checked by the
   version that you are working on.
3. Read [`AGENTS.md`](../../AGENTS.md). It has the rules, and the checks to run before a commit.

**To try your change, make a throwaway project.** All worktrees share one folder of Git hooks, so installing from a worktree would
change the hooks of everybody who works there. That is why `install` refuses it there, and says so. Do this instead:

```sh
git init /tmp/try
python3 home_keeper.py install /tmp/try
```

### How a change is made

Each step in the picture is a skill: written instructions for an AI helper, which you start by name.

```mermaid
flowchart TD
    idea["An idea"] --> grill["Questions first<br/>(grill-with-docs)"]
    grill --> spec["One plan<br/>(to-spec)"]
    spec --> tickets["Small tickets<br/>(to-tickets)"]
    tickets --> build["Build one<br/>(implement)"]
    build --> review["A fresh look<br/>(code-review)"]
    review --> self["Used here first,<br/>then elsewhere"]
```

| Skills | Where they come from | What for |
| --- | --- | --- |
| Those in the picture, and more | [Matt Pocock's skills](https://github.com/mattpocock/skills), a plugin that updates itself. Once on each computer: `claude plugin install mattpocock-skills@claude-plugins-official --scope project` | From an idea to a reviewed ticket |
| `py-setup`, `py-style`, `py-cli`, `py-test` | [`opinionated-python-lite`](https://github.com/ashbrener/opinionated-python-lite). They are in `.agents/skills/`. | How the Python is written and tested |

### Where everything is

| Folder or file | What is in it |
| --- | --- |
| `skills/home-setup/`, `skills/home-architecture/`, `skills/home-best/`, `skills/home-handoff/` | Four of the five skills |
| `skills/home-repair/` | The fifth skill. Also the script: `home_keeper.py`, with its modules in `keeper/`. The script is in this folder because `npx skills` copies only the folder of a skill, and drops links. |
| `home_keeper.py` | A link to that script, for short commands |
| `.home-keeper/` | The settings for this project itself, and links to the script |
| `.claude-plugin/` | Lets Claude Code and Codex install the skills |
| `tests/` | They run the real script on real, throwaway Git projects |
| `trials/` | Measures how good an AI model is at the [sweep](check-after-each-reply.md) |
| `docs/guide/` | These pages |
| `docs/agents/` | Tells AI helpers how work is done here, such as where tickets are |
| [`docs/tools-checked.md`](../tools-checked.md) | Other tools that we looked at, and why we use them or not |

Each module in `keeper/` does one job, and its first line says which. `commands.py` reads what was typed, and calls the others. A
test guards which module may use which.

### Measure an AI model

The [sweep](check-after-each-reply.md) asks an AI model about new text. Run this when you change that question, or when there is a
new model. It asks real models, so it uses some of what you pay for:

```sh
python3 -m trials.models
```

It gives 34 made-up files, good and bad, to Claude Sonnet in Claude Code and to GPT 6.2 Sol in Codex. You see what each one
missed, its false alarms, the time and the tokens. A model passes when it reaches all four marks:

| What | At least |
| --- | --- |
| Private details, and text about another project, that it finds | 95% |
| Other problems that it finds | 80% |
| Good files that it leaves alone | 80% |
| Answers that come within 20 seconds and can be used | 95% |

- `--save FILE` keeps the answers, and `--saved FILE` scores them again without asking a model.
- **The made-up files are in `skills/home-setup/`,** because other projects need them too. When somebody there chooses [another
  model](check-after-each-reply.md#use-another-model), `try_model.py` gives it ten of them.

## Where to go next

- [How it works](how-it-works.md)
- [Install it](install.md)
- [Back to the front page](../../README.md)
