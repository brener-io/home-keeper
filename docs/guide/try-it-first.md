# Try it first

[Back to the front page](../../README.md)

You worked on your notes for months, and now a new tool wants to shorten them. What if it throws away the one line that
you need? So try it on a copy, compare, and then decide.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex.
- **Note:** a text file that tells your helper about your project.
- **Git:** a free program that remembers every saved step of your project. Such a step is a **commit**.
- **Branch:** a version of your project that Git keeps beside the others.

## What happens to your project

**While you try, none of your files change.** The work is done in a separate folder next to yours, on a branch of its own.
Nothing of HomeKeeper runs by itself in your project. Git keeps one more branch, with your project as it was at your last commit:
your **starting point**. That is your way back.

Files that you didn't commit aren't part of it. Your helper names them.

## Try it

First [install HomeKeeper](install.md). Then:

1. Open your helper in the folder of your project. Type `/home-keeper:home-setup`, or `$home-keeper:home-setup` in Codex. Did you
   install it with `npx`? Then [leave out](install.md#type-the-name-of-a-skill) `home-keeper:`. When it asks, choose to
   try it first.
2. **Look at the plan.** It shows what would happen to each note. Ask for a change, or say yes.
3. If your project has a Git server, such as GitHub, your helper asks if a copy of the starting point may go there. Commits that
   aren't there yet go along, and it names them first. "No" is fine too.
4. **Wait a few minutes,** and look at the result. It begins with what is better and what isn't, and shows your notes
   before and after. A second helper that didn't do the work says what is missing.

**Stopped halfway?** Type the same again another day. Your helper names the open steps, and you choose: "Go on", or "Keep only
what is done".

**Do you work with others?** They only see what you let your helper send to the server, as one more branch there.

## Then you choose

**Keep nothing.** Your helper lists what goes: the separate folder, its branch and the starting point. After one more yes it is
gone, and your project is as it was. It asks about a copy on your Git server first.

**Keep all of it.** Your helper asks before each step:

1. May it bring your newest commits, and your colleagues', into the separate folder? If the same lines changed, you choose.
2. May it **merge** it, which puts the new notes in your own folder? Or it sends the branch to the server, and a
   colleague joins it there.
3. May the separate folder go?
4. Which checks may run by themselves? These are [the last questions of the setup](set-up-a-project.md#what-setup-asks).

**Keep all except some.** Each step of the clean-up has a number, so you can say "all except 2". If another number needs that
one, your helper says so.

**Did somebody already join it by hand, with Git?** Type the same as at the start. Your helper finds it, names the open
steps, and finishes it after your yes, with one more merge. Only then can your old notes come back in one go.

## Go back later

You kept it, and now you miss a text. Ask your helper for it, or look yourself in a terminal, a window for typed commands. The
starting point is a branch whose name ends in the day that you started, so put in yours:

```sh
git show before-home-keeper-2026-12-30:STATUS.md
```

This puts it back, over the one that is there now:

```sh
git checkout before-home-keeper-2026-12-30 -- STATUS.md
```

That branch also stays when you take HomeKeeper out.

## Take it out again

Type this, or the same with your own way to start it:

```text
/home-keeper:home-setup take home-keeper out
```

You first see what goes and what stays, then up to three questions. Nothing changes before your yes:

- **Take HomeKeeper out?** Its folder and its checks go. Your notes and your own checks stay as they are now.
- **May this be deleted too?** Only if HomeKeeper's folder has something that is nowhere else.
- **Put your old notes back?** They come back as they were at the starting point. Notes that the clean-up made go
  away, unless they changed since.

**Did you change a note since, or did it change during the try-out?** Then you see each version. The note
stays as it is now, unless you choose the old one. Notes that you wrote later stay too.

Your helper only commits this after your yes. The five skills that you installed stay until you [delete those
too](when-something-goes-wrong.md#take-it-out).

## What nobody tried yet

Nobody tried this on Windows, with a real pull request, or with a Git server on the internet. The rest worked in
Claude Code and in Codex, with a folder as the server. Codex asked for permission 17 times in one trial and 45 in another.
