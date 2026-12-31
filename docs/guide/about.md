# About HomeKeeper

[Back to the front page](../../README.md)

After a few weeks of work with an AI helper, a project is full of notes, and nobody knows which ones are still true. Your helper
believes them all. HomeKeeper is there to stop that.

An **AI helper** is a program that builds software with you, such as Claude Code or Codex. It remembers nothing from one
conversation to the next. So it depends on **notes**: text files in your project that say how things work, and what the rules are.

This page says where everything about HomeKeeper is written, why it exists, and how you can help.

## Every page

Here is where each subject is:

| You want to know | Page |
| --- | --- |
| What it would change, before you install it | [Take a first look](first-look.md) |
| How to install it, and how you get newer versions | [Install HomeKeeper](install.md) |
| What the setup asks and changes, and where ideas and tasks go | [Set up a project](set-up-a-project.md) |
| How to try it before you decide, go back, and take it out | [Try it first](try-it-first.md) |
| The four rules for notes, and when they are checked | [How it works](how-it-works.md) |
| How to clean up all your notes, or keep `STATUS.md` short | [Clean up notes](clean-up-notes.md) |
| How to keep the name of a client out | [Keep private names out](private-names.md) |
| The sweep, after each reply and before a commit, and the review before a push | [The check after each reply](check-after-each-reply.md) |
| How to start fresh without losing anything | [Go on in a new conversation](new-conversation.md) |
| How to get your project described | [Write the architecture down](architecture.md) |
| What to do with a choice that you can't judge | [Let the agent decide](let-the-agent-decide.md) |
| What it uses of your AI plan, and which company sees your text | [What it costs](what-it-costs.md) |
| What a message means, how to get a file back, how to take it out, and what it can't do | [When something goes wrong](when-something-goes-wrong.md) |
| Every setting and every command | [Settings and commands](settings-and-commands.md) |
| How to work on HomeKeeper itself | [Work on it yourself](#work-on-it-yourself) |

## Why it exists

Many projects look like this:

- **The rules are too long.** The file that your helper reads at the start of every conversation has grown to thousands of words,
  and your helper starts to miss some of them.
- **There are notes everywhere.** Plans, lists and summaries pile up, and nobody knows which one is still valid.
- **Some notes are wrong.** The program changed, and the note didn't.
- **Private things slip in.** Something that you mentioned once is now in the project, for everyone who can see it.

**Your helper believes what it reads.** It can't tell an old note from a new one. If a note says that people log in with a
password, and that changed long ago, it may well build the wrong thing. You then lose time finding out why.

The idea behind HomeKeeper is simple. Write down little, keep it true, and put it where people will look.

## Who made this

I'm **[Ash Brener](https://github.com/ashbrener)**. For 25 years I've designed systems, among them planetary-scale platforms where hundreds of millions of people have had hundreds of billions of conversations. I built HomeKeeper because my AI helpers kept drowning in their own notes.

## What it costs to use, and what you may do with it

You pay nothing for HomeKeeper. It has the [MIT licence](../../LICENSE): you may use it, change it and pass it on, also in paid
work, as long as the text of that licence stays with it. It comes without any guarantee.

## Where it was tried

- **On a Mac:** in real conversations with Claude Code and Codex, in a terminal. Their desktop apps weren't tried. With a small
  model in Codex, the setup didn't always finish.
- **On Linux:** only its automatic tests, and they pass. No AI helper worked with it there yet.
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
| `skills/home-repair/` | The fifth skill. Also the script: `home_keeper.py`, with its modules by subject in `keeper/`. It is here because `npx skills` copies only the folder of a skill, and drops links. |
| `home_keeper.py` | A link to that script, for short commands |
| `.home-keeper/` | The settings for this project itself, and links to the script |
| `.claude-plugin/` | Lets Claude Code and Codex install the skills |
| `tests/` | Tests by subject: they run the real script on throwaway Git projects |
| `trials/` | Measures how good an AI model is at the [sweep](check-after-each-reply.md) |
| `docs/guide/` | These pages |
| `docs/agents/` | Tells AI helpers how work is done here, such as where tickets are |
| [`docs/tools-checked.md`](../tools-checked.md) | Other tools that we looked at, and why we use them or not |

### Measure an AI model

The [sweep](check-after-each-reply.md) asks an AI model about new text. Run this when you change that question, or when there is a
new model. It asks real models, so it uses some of what you pay for:

```sh
python3 -m trials.models
```

It gives made-up files, good and bad, to the models that the sweep uses. You see what each one missed, its false alarms, the time
and the tokens, and whether it passed.

## Where to go next

- [How it works](how-it-works.md)
- [Install it](install.md)
