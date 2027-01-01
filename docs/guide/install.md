# Install HomeKeeper

[Back to the front page](../../README.md)

Your AI helper doesn't know HomeKeeper by itself, so you first add it.

What you add is five **skills**. A skill is a written instruction that teaches your helper one job.
[What each one does](../../README.md#five-skills). A skill starts when you type its name. Only [the
review](check-after-each-reply.md#before-a-push), which is off until your yes, uses one by itself: `home-best`. Adding them
doesn't touch your notes. That starts only when you [set up a project](set-up-a-project.md), and it asks you first.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project.
- **Project:** a folder with work that belongs together, such as a website.
- **Note:** a text file whose name ends in `.md` or `.mdx`, which tells your helper about your project.
- **Terminal:** a window for typed commands. On a Mac, that is the app Terminal.

## What you need

| You need | What it is for | Look if you have it |
| --- | --- | --- |
| **[Claude Code](https://code.claude.com/docs/en/overview) or [Codex](https://developers.openai.com/codex)** | Your AI helper. HomeKeeper was [tried with these two](about.md#where-it-was-tried). | You can open it |
| **[Git](https://git-scm.com/downloads)** | A free program that remembers every saved step of your project. Such a step is called a **commit**. | `git --version` |
| **[Python](https://www.python.org/downloads/) 3.9 or newer** | A free program that HomeKeeper runs with | `python3 --version`, or `py -3 --version` on Windows |
| **Access** | HomeKeeper is still private. Its owner has to let you in on GitHub, the website where it is kept. You also need a free account there. Git has to [know you there too](#let-git-know-you-on-github). | [Its page](https://github.com/brener-io/home-keeper) opens |

Type the commands in the last column in a terminal. If you see a name and a number, such as `Python 3.9.6`, you have it. If not,
its name in the table leads to the download. On Windows, type `py -3` wherever a command here starts with `python3`, or `python`
if there is no `py`.

Only Python can wait: the setup looks for it, and offers to install it.

### Let Git know you on GitHub

You do this once. Install [GitHub's own free program](https://cli.github.com), `gh`. In a terminal, type `gh auth login`, and
then `gh auth setup-git`.

## Pick one way

Not sure? Take the first one. Use only one way for each helper, because with two you get every skill twice.

### Let your helper do it

Copy the text from [the front page](../../README.md#set-it-up) and paste it into your helper. It picks the way that fits, and
tells you what to type next. It may first ask if it can run a command, or give you the command to run yourself.

**For the helper:** are you Claude Code or Codex? Then run the terminal commands under your own name below. `npx` is for other
helpers.

### Claude Code

Here the skills come as a **plugin**, a free add-on.

1. Type this in Claude Code:

   ```text
   /plugin install home-keeper --marketplace brener-io/home-keeper
   ```

2. If it asks whether it may add the marketplace, the list that HomeKeeper is on, type `y`. If it asks where you want it,
   "Install for you" is chosen already, and means all your projects: press Enter. Or pick only the project you are in.
3. Type `/home-keeper:home-setup` to set up the project that is open. Doesn't Claude Code know
   it? Close it, open it again, and type it once more.

Or in a terminal, instead of steps 1 and 2:

```sh
claude plugin install home-keeper --marketplace brener-io/home-keeper
```

### Codex

1. Type these two lines in a terminal. They add HomeKeeper as a plugin for all your projects:

   ```sh
   codex plugin marketplace add brener-io/home-keeper
   codex plugin add home-keeper@home-keeper
   ```

2. Close Codex and open it again in your project.
3. Type `$home-keeper:home-setup`.

### Another helper, or the files in your project

This puts the skills in the folder of one project, so you do it again for the next one. It needs
[Node.js](https://nodejs.org), a free program that brings the command `npx`.

1. In a terminal, type `cd`, a space, and the place of your project's folder, such as `cd ~/my-shop`. Then type:

   ```sh
   npx skills add brener-io/home-keeper
   ```

2. Does it ask if it may install `skills`? Press Enter: that program fetches HomeKeeper's skills. In the list, press the
   space bar at "Select All". Press Enter, also at each question after that. At the end it can offer `find-skills`, from somebody else:
   type `n`.
3. Close your helper and open it again. Type `/home-setup`, or `$home-setup` in Codex.

### Only home-check, without skills

For somebody who is used to a terminal. **home-check** is the part of HomeKeeper that looks at new work by itself. Here it
does that at each commit. You fill in [the settings](settings-and-commands.md#settings) in a file in your project.

```sh
git clone https://github.com/brener-io/home-keeper
cd home-keeper
python3 home_keeper.py install ~/path/to/your-project
```

## Type the name of a skill

The other pages give only the name of a skill, such as `home-setup`. What you type depends on your helper, and on how you added
the skills:

| | In Claude Code | In Codex |
| --- | --- | --- |
| As a plugin | `/home-keeper:home-setup` | `$home-keeper:home-setup` |
| With `npx` | `/home-setup` | `$home-setup` |

## How updates reach you

HomeKeeper is in two places: the skills on your computer, and a small **copy** of its program in
each project that you set up. With that copy, home-check works for everybody on the project.

```mermaid
flowchart TD
    new["A new version"] --> skills["The skills<br/>on your computer"]
    skills -- "by itself after one yes,<br/>or when you ask" --> copy["The copy<br/>in your project"]
    copy -- "you commit it" --> team["Everybody else<br/>on the project"]
```

### The skills

- **Claude Code** updates them after you turn that on once. Type `/plugin`, choose Marketplaces, then home-keeper, then "Turn on
  auto-update", and start Claude Code again. A new version then comes while you work, for the next conversation.

  **Isn't "Turn on auto-update" there?** Claude Code's own updates are off. Type `/config`, choose "Auto-update
  channel", then "Enable with latest channel", and start it again. Still off? Take out the variable that stops them,
  such as `DISABLE_AUTOUPDATER`. To update only plugins, put `"FORCE_AUTOUPDATE_PLUGINS": "1"` under `"env"` in
  `~/.claude/settings.json` instead.
- **Codex** does it by itself, when you open it for the first time after you restarted your computer.
- **Added with `npx skills`?** Type `npx skills update` in a terminal, in your project's folder, and press Enter.

If Claude Code or Codex can't fetch a new version, it doesn't tell you, and you keep the old one. Perhaps [Git
doesn't know you on GitHub](#let-git-know-you-on-github).

To see which version a project has, and how newer ones get to your computer, type this in the project's folder:

```sh
python3 .home-keeper/home_keeper.py version
```

### The copy in your project

`home-setup` asks once for each project if the copy may stay up to date by itself. After your yes, HomeKeeper looks when a
conversation starts. If your skills are newer, it replaces the copy and says:

```text
home-keeper: The copy of home-keeper in my-shop/.home-keeper is version 5 now. It was version 3. The change is there to commit. Its new files come along with: `git add .home-keeper/home_keeper.py .home-keeper/keeper`.
```

- **You commit the new copy,** and then the others get it too. Your settings and rules stay.
- **The new version is tried first.** If it doesn't work, the old one stays.
- **Did somebody change the copy, or update it already?** Then you hear what to do.
- **Did you put an older version back?** Then that one stays.
- **Is it in the way** when you get the work of others from Git? The same message says how to put the old copy back.

Did you say no? Then start the setup again whenever you want a newer copy. Without the skills, go to the folder where you
downloaded HomeKeeper. Type `git pull`, which gets the newest version, and then `python3 home_keeper.py renew` with your
project's folder behind it.

## Where to go next

- [Set up a project](set-up-a-project.md): what the setup asks, and what it changes
- Not sure yet? [Try it first](try-it-first.md)
- [What it costs](what-it-costs.md), and [what leaves your computer](what-it-costs.md#what-leaves-your-computer)
- [Take it out again](when-something-goes-wrong.md#take-it-out)
