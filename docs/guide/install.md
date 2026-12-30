# Install HomeKeeper

An AI helper, such as Claude Code or Codex, is a program that reads and changes the files of your project when you ask it to. A
**project** is a folder with work that belongs together, such as a website. In it are **notes**, text files that tell your
helper how the project works. HomeKeeper keeps those notes short and true, but your helper doesn't know HomeKeeper by itself.

So you first add it to your helper. This page shows how, and how newer versions reach you later.

What you add is five **skills**. A skill is a written instruction that teaches your helper one job, such as `home-setup`, which
sets up a project. [What each one does](how-it-works.md#what-it-adds-to-your-project). A skill starts only when you type its name. Adding
them doesn't touch your notes. That starts only when you [set up a project](set-up-a-project.md), and it asks you first.

## What you need

| You need | What it is for | Look if you have it |
| --- | --- | --- |
| **[Claude Code](https://code.claude.com/docs/en/overview) or [Codex](https://developers.openai.com/codex)** | Your AI helper. HomeKeeper was tried with these two. | You can open it |
| **[Git](https://git-scm.com/downloads)** | A free program that remembers every saved step of your project. Such a step is called a **commit**. | `git --version` |
| **[Python](https://www.python.org/downloads/) 3.9 or newer** | A free program that runs HomeKeeper's checks on your notes | `python3 --version`, or `py -3 --version` on Windows |
| **Access** | HomeKeeper is still private. Its owner has to let you in on GitHub, the website where it is kept, so ask them. For that you need an account there, which is free. | [Its page](https://github.com/brener-io/home-keeper) opens |

You type the commands in the last column in a **terminal**, a window for typed commands. On a Mac, that is the app Terminal. You
have the program if you see its name and a number, such as `Python 3.9.6`. If not, its name in the table leads to the download.
On Windows, type `py -3` wherever a command here starts with `python3`, or `python` if there is no `py`.

Only Python can wait: the setup looks for it, and offers to install it.

## Pick one way

Not sure? Take the first one. Use only one way for each helper, because with two you get every skill twice.

### Let your helper do it

Copy the text from [the front page](../../README.md#start-in-three-steps) and paste it into your helper. It picks the way that
fits, and tells you what to type next. It may first ask if it can run a command, or give you the command to run yourself.

### Claude Code

Here the skills come as a **plugin**, which is a free add-on.

1. Type this in Claude Code:

   ```text
   /plugin install home-keeper --marketplace brener-io/home-keeper
   ```

2. A screen asks where you want it. "Install for you" is chosen already, and means all your projects. Press Enter. You can also
   pick only the project that you are in.
3. Type `/home-keeper:home-setup` to set up the project that is open. Does Claude Code not know it? Close Claude Code, open it
   again, and type it once more.

Would you rather use a terminal? Then step 1 is this, and step 2 falls away:

```sh
claude plugin install home-keeper --marketplace brener-io/home-keeper
```

### Codex

1. Type these two lines in a terminal, one after the other. They add HomeKeeper as a plugin, a free add-on, for all your
   projects:

   ```sh
   codex plugin marketplace add brener-io/home-keeper
   codex plugin add home-keeper@home-keeper
   ```

2. Close Codex and open it again in your project.
3. Type `$home-keeper:home-setup`.

### Another helper, or the files in your project

This puts the skills in the folder of one project, so you do it again for the next one. It works with many helpers, but we only
tried it with Codex. It needs [Node.js](https://nodejs.org), a free program that brings the command `npx`.

1. In a terminal, type `cd`, a space, and the place of your project's folder, such as `cd ~/my-shop`. Then type:

   ```sh
   npx skills add brener-io/home-keeper
   ```

2. Pick all five skills, and press Enter at each question after that. At the end it can offer `find-skills`, which is made by
   somebody else. Type `n` for that one.
3. Close your helper and open it again. Type `/home-setup`, or `$home-setup` in Codex.

### Only the checks, without skills

For somebody who is used to a terminal. You get the checks at each commit. Nobody asks you anything, and you fill in
[the settings](settings-and-commands.md#settings) yourself, in a file in your project.

```sh
git clone https://github.com/brener-io/home-keeper
cd home-keeper
python3 home_keeper.py install ~/path/to/your-project
```

## How updates reach you

You need this part only later. HomeKeeper is in two places: the skills on your computer, and a small **copy** of its program in
each project that you set up. The copy is there so that the checks work for everybody on the project. A new version reaches the
skills first, and then the copy.

```mermaid
flowchart TD
    new["A new version"] --> skills["The skills<br/>on your computer"]
    skills -- "by itself after one yes,<br/>or when you ask" --> copy["The copy<br/>in your project"]
    copy -- "you commit it" --> team["Everybody else<br/>on the project"]
```

### The skills

- **Claude Code** updates them after you turn that on once. Type `/plugin`, choose Marketplaces, then home-keeper, then "Turn on
  auto-update". Then close Claude Code and open it again. From then on it fetches a new version while you work, and uses it in
  your next conversation.
- **Codex** does it by itself, when you open it for the first time after you restarted your computer.
- **Added with `npx skills`?** Type `npx skills update` in a terminal, in your project's folder.

If Claude Code or Codex can't fetch a new version, it doesn't tell you. You keep the version that you have, and it goes on
working. One reason can be that Git doesn't remember who you are on GitHub. With
[GitHub's own free program](https://cli.github.com), `gh`, you put that right once: type `gh auth login`, and then
`gh auth setup-git`.

To see which version a project has, and how newer ones get to your computer, type this in the project's folder:

```sh
python3 .home-keeper/home_keeper.py version
```

### The copy in your project

`home-setup` asks once for each project if the copy may stay up to date by itself. After your yes, HomeKeeper looks when a
conversation starts. If your skills are newer, it replaces the copy and tells you, for example:

```text
home-keeper: The copy of home-keeper in my-shop/.home-keeper is version 5 now. It was version 3. The change is there to commit.
```

- **Replacing goes by itself, the commit is yours.** The others get the new copy after that. Your settings and your rules stay
  as they are.
- **The new version is tried first.** If it doesn't work, the old one stays.
- **Did somebody change the copy?** Then nothing is replaced before you say yes to losing that change.
- **Did somebody else on the project update it already?** Then you hear how to get theirs.
- **Did you put an older version back?** Then that version isn't replaced by the one that you just took out.
- **Is it in the way** when you get the work of others from Git? The same message says how to put the old copy back.
- **In an extra folder of the same project,** which Git calls a worktree, nothing is replaced. The new copy gets there with your
  other changes.

Did you say no? Then start the setup again whenever you want a newer copy. Without the skills, go to the folder where you
downloaded HomeKeeper. Type `git pull`, which gets the newest version, and then `python3 home_keeper.py renew` with your
project's folder behind it.

## What was tried

All of this was on a Mac, in a terminal. The desktop apps of both helpers, Windows and Linux weren't tried.

| Way | How far we got |
| --- | --- |
| Claude Code | For one project: up to the first question of the setup. For all projects: only that it installs. |
| Codex | It installs. We didn't get to the first question this way, because it can only be added for all projects at once. |
| `npx skills`, in Codex | Up to the first question of the setup |
| Text to paste | Both helpers picked the right way. We used a longer text than the one on the front page now. |

The rest of the setup was tried separately, in both helpers and in made-up projects. With a small model in Codex, it didn't
always finish. `home-setup`, `home-repair` and `home-best` were used in both Claude Code and Codex, `home-architecture` only in
Claude Code. `home-best` was only used on small, made-up projects.

## Where to go next

- [Set up a project](set-up-a-project.md): what the setup asks, and what it changes.
- [What it costs](what-it-costs.md) and [what leaves your computer](what-it-costs.md#what-leaves-your-computer).
- [Take it out again](when-something-goes-wrong.md#take-it-out).
- [Back to the front page](../../README.md).
