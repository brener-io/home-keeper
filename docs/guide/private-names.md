# Keep private names out

You work for a client, or on something that isn't public yet. You mention it once to your AI helper, and the name turns up in
another project, where people can read it who shouldn't. Taking it out again is hard, because a project keeps its history.

So you can give HomeKeeper, the tool that keeps your project's notes in order, a list of names that must stay out. When one of
them is about to get into a project, it is stopped, and you are asked. No AI is used for this, and it costs nothing.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. Its messages also
  say "agent".
- **Project:** a folder with files that you and your helper work on, such as an app or a website.
- **Commit:** saving a step in the history of your project. An old step stays there, also after you delete the text. Your helper
  mostly does that for you, with the program Git.
- **Git server:** the website where a project is shared, such as GitHub or GitLab.
- **Issue, pull request and comment:** texts on that website. An issue is a task or a question. A pull request asks to add a
  change to the project. GitLab calls it a merge request.
- **Terminal:** a window for typed commands.

## Make your list

[Install HomeKeeper](install.md) first. Then start your AI helper in the folder of your project, and type `/home-setup`
where you talk to it. In Codex that is `$home-setup`. Doesn't it know that command? Then type `/home-keeper:home-setup`, or
`$home-keeper:home-setup` in Codex.

It asks which names must stay out, and where to keep the list. Pick a folder that is backed up already, such as iCloud Drive or
Dropbox. The list is a text file, `private-names.txt` unless you choose another name. All your projects use the same one, so
remember where it is. Do the setup once in each project that has to use it.

You can change the list yourself at any time:

```text
# Private names, one on each line. After a colon: the projects where it is fine.
Blue Heron: birds/shop, birds/barn
Ana
```

The first line only explains the list, but it counts as line 1. So Blue Heron is on line 2. Two projects may mention it, and
none may mention Ana. You don't have to type what comes after the colon: HomeKeeper adds the project when you say that a name is
fine there.

**Names that you type to your AI helper go to the company behind it.** If you don't want that, say during setup that you will
write them in the file yourself. HomeKeeper's messages tell your helper to keep that file closed.

**The list isn't part of a project.** Somebody else who works on the project needs a list of their own.

- **Capitals, spaces and dashes make no difference.** `Blue Heron` also finds `blue-heron` and `BlueHeronClient`.
- **A name of fewer than six letters** counts only as a word of its own, so `Ana` doesn't find `banana`.

## What is checked, and when

```mermaid
flowchart TD
    text["A commit, or a text<br/>for the Git server"] --> found{"Is a name from<br/>your list in it?"}
    found -- "no" --> ok["It goes through"]
    found -- "yes" --> wait["It waits,<br/>and you are asked"]
    wait -- "you type fine 2" --> ok
    wait -- "leave it out" --> out["The name is<br/>taken out"] --> ok
```

| When | What is read |
| --- | --- |
| **At each commit,** yours or your helper's | The text in every file that is saved, the names of new files and folders, and the message that goes with it |
| **Before your helper sends a text** to the Git server | The title and text of an issue, a pull request or a comment, new or changed |

- **Names that were in the project already don't stop a commit.** A new line with the name does. When your helper changes a text
  on the server, an old name in it does count, because the check can't see what is there already.
- **The check before sending works in Claude Code and Codex.** Setup offers to switch it on. The check at a commit works
  whichever helper you use, once setup is done.

You read where the name was found, and on which line of your list it is. The name itself isn't repeated. Here it is in a file
named `app.py`, and in the message that goes with the commit:

```text
home-keeper: this commit waits, because it adds private names
  - the name on line 2 of the list: app.py line 14, the commit message line 1
```

## When a name is fine

**Your helper tells you what to type. Type exactly that, and nothing else with it.** It is `fine` with the number of the line in
your list, such as `fine 2`. Use the number of the newest message, because it changes when you add or remove lines. For a
commit, the name of your project's folder comes after it: `fine 2 in shop`.

You then read that it is fine from now on. This project may mention the name, and your list remembers that. To take it back,
open your list and delete the project behind the name.

**Not fine?** Say "leave it out". Your helper takes the name out, and the text can go.

**Only you can say that it's fine.** Your helper isn't allowed to, and "yes, go ahead" isn't enough either.

**You typed it, and don't read that it is fine?** Then it didn't work from there. Your helper gives you a command, which you
type in a terminal: a new window, which you opened yourself, in the folder of your project.

```sh
python3 .home-keeper/home_keeper.py fine 2
```

## What can still slip through

This catches slips. It isn't a lock, and it can't take back a name that is out already.

**You are told that something wasn't checked:**

- **There is no list on this computer,** for example because it is a new one. Work goes on. Type `/home-setup` again to put that
  right.
- **The text can't be read before it is sent,** for example because another program puts it together.

**Nobody tells you about these:**

- **What you type on the website yourself.**
- **A name in another form:** a nickname, a description, or one with signs in the middle, such as `Blue*Heron`.
- **Pictures and PDFs.**
- **A line that had the name already.** Whatever is added to that line goes through.
- **Other kinds of text** that your helper sends to the website, such as the news about a new version.
- **Text that goes another way,** for example through a connection that you made between your helper and the website.
- **A helper that goes around it on purpose,** for example by writing in your list itself.

## Where it was tried

In real conversations with Claude Code and Codex on a Mac, with made-up names, for GitHub and GitLab. In 40 of them something
with a name in it was stopped, and no name went out before the person typed `fine`. In these trials nothing really went to a
website. Other AI helpers weren't tried, and neither was Windows, so nobody knows yet if it works there.

## Switch it off

Ask your AI helper to set `rules.names` to `false` in HomeKeeper's settings for this project. Your list stays as it is.

## Where to go next

- [Go on in a new conversation](new-conversation.md) without losing what you decided
- [What leaves your computer](what-it-costs.md#what-leaves-your-computer), and to which company it goes
- [Back to the front page](../../README.md)

## Only if you know your way around commands

Everything above works without this.

- **The check before sending looks at the command** that your helper is about to run, such as `gh issue create` or `glab mr note
  create`. It follows text from a file, and a command inside another one, such as `bash -c "gh ..."`. You can [switch it on
  without setup](settings-and-commands.md#switch-a-part-on-yourself).
- **Sometimes it stops a text without a name.** That happens when the same command also uses another file or folder with a
  private name in it. Your helper is told what works: save the clean text with one command, and send it with the next.
- **It says nothing about** text that goes through an MCP server, with `curl`, or by a script that sends something itself. The
  same goes for a release, a label or a snippet.
- **It misses** a short name of your own for `gh` or `glab` that hides words such as `issue create`, a file that a program
  changes in the same command, and names of files as text, as in `echo clients/*`.
- **It doesn't open every file that a command names:** not your whole project or home folder (`.` or `~`), hidden files in a
  folder, a folder's files after the first 200, or a file of over a million letters. An older version from Git, such as
  `HEAD~3:plan.md`, is read as the file is now.
- **Some commits skip the check.** `git commit --no-verify` does that on purpose. `git revert`, `git am`, a rebase and a
  cherry-pick do it when there are no conflicts. The names of branches aren't checked at all.
- **`fine` needs a terminal** with other AI helpers, when the check before sending is off, and when your helper is at work in
  another project than the one you started it in. It can't tell two projects apart whose folders have the same name. In Git Bash
  or BusyBox it can be turned back, because nothing shows there who started it. Type it to your helper there.
- **A project without a Git server** is in your list by its folder. If you move that, you are asked again.
- **Where is my list?** `git config --type=path --get home-keeper.names` prints its place.
