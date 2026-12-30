# Try it first

[Back to the front page](../../README.md)

You have notes that you worked on for months, and now a new tool wants to shorten them. What if it throws away the one line that
you need? So try it on a copy, compare, and only then decide.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex.
- **Note:** a text file that tells your helper about your project.
- **Git:** a free program that remembers every saved step of your project. Such a step is a **commit**.
- **Branch:** a version of your project that Git keeps beside the others.

## What happens to your project

**While you try, none of your files change.** All the work is done in a separate folder next to yours, on a branch of its own.
Your notes, your code and your settings stay as they are, and nothing of HomeKeeper runs by itself. Git keeps one more branch, with
your project as it was at your last commit: your **starting point**. That is your way back.

Files that you didn't commit aren't part of the try-out. They stay in your own folder, and your helper names them.

## Try it

First [install HomeKeeper](install.md). Then:

1. Open your helper in the folder of your project. Type `/home-keeper:home-setup`, or `$home-keeper:home-setup` in Codex. Did you
   install it with `npx`? Then [leave out](install.md#type-the-name-of-a-skill) `home-keeper:`. When it asks, choose to
   try it first.
2. **Look at the plan.** It shows each note, and what would happen to it. Nothing is made yet. Ask for a change, or say yes.
3. If your project has a Git server, such as GitHub, your helper asks if a copy of the starting point may go there. "No" is fine:
   the one on your computer is enough.
4. **Wait a few minutes,** and look at the result. You see your notes before and after. A second helper that didn't do the work
   compares the two, and says what is missing, worse or better.

Stopped halfway, or want to think about it? Type the same again another day. It finds the try-out and tells you how far it is.

## Then you choose

**Keep nothing.** Your helper lists what goes: the separate folder, its branch and the starting point. After one more yes it is
gone, and your project is as it was. Is there a copy on your Git server? Then it first asks if that can go too.

**Keep all of it.** Your helper asks before each step:

1. May it bring your newest commits into the separate folder? Your own folder doesn't change yet.
2. May it **merge** it, which puts the result in your own folder? From here on, your notes are the new ones. What you didn't
   commit stays.
3. May the separate folder go?
4. Which checks may run by themselves? These are [the last questions of the setup](set-up-a-project.md#what-setup-asks).

**Keep all except some.** Each step of the clean-up has a number, so you can say "all except 2". Sometimes another number needs
that one. Your helper then says so, and lets you choose. You can still change your mind before the merge.

## Go back later

You kept it, and now you miss a text. Ask your helper for it, or look yourself in a terminal, a window for typed commands. The
starting point is a branch whose name ends in the day that you started, so put in yours:

```sh
git show before-home-keeper-2026-12-30:STATUS.md
```

That only shows the old `STATUS.md`. This puts it back, over the one that is there now:

```sh
git checkout before-home-keeper-2026-12-30 -- STATUS.md
```

Keep that branch as long as you may need it. It also stays when you take HomeKeeper out.

## Take it out again

Type what you typed to start it, with three words behind it. In Claude Code, for example:

```text
/home-keeper:home-setup take home-keeper out
```

You first see what goes and what stays. Then come these questions, and nothing changes before your yes:

1. **Take HomeKeeper out?** Its folder and its checks go. Your notes and your own checks stay as they are now.
2. **May this be deleted too?** You only get this if HomeKeeper's folder has something that is nowhere else.
3. **Put your old notes back?** They come back as they were at the starting point. Notes that the clean-up made go away.

**Did you change a note since?** Then you see how the old and the new one differ, and that note stays as it is now unless you
choose the old one. Notes that you wrote later stay too.

Look at it first: your helper only commits it after your yes. The five skills that you installed stay until you [delete those
too](when-something-goes-wrong.md#take-it-out).

## What we tried, and what we didn't

We did this on a Mac in Claude Code, in made-up projects, without the plugin: keep all, keep a part, keep nothing, stop halfway,
and take it out with the old notes back. After each one we compared the files with those of before.

In Codex we only saw the plan, a try-out that it found again, and the list of what goes. The rest should work there too, once you
allow it, but nobody tried that. Nor did we try Windows, a pull request, or a Git server on the internet.
