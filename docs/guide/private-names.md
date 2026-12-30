# Keep private names out

[Back to the front page](../../README.md)

You work for a client, or on something that isn't public yet. You mention it once to your AI helper, and the name turns up in
another project, where people can read it who shouldn't. Taking it out again is hard, because a project keeps its history.

So you can give HomeKeeper, an add-on for your helper, a list of names that must stay out. When one of them is about to get into a
project, it is stopped, and you are asked. No AI is used for this, and it costs nothing.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. Its messages also
  say "agent".
- **Commit:** saving a step in the history of your project. An old step stays there, also after you delete the text. Your helper
  mostly does that for you, with the program Git.
- **Git server:** the website where a project is shared, such as GitHub or GitLab.
- **Issue, pull request and comment:** texts on that website. An issue is a task or a question. A pull request asks to add a
  change to the project. GitLab calls it a merge request.
- **Terminal:** a window for typed commands.

## Make your list

[Install HomeKeeper](install.md), and [set up your project](set-up-a-project.md). The setup asks which names must stay out, and
where to keep the list. Pick a folder that is backed up already, such as iCloud Drive or Dropbox. The setup makes the list
there, a text file named `private-names.txt` unless you choose another name, and remembers where it is. All your projects use
the same one. Do the setup once in each project that has to use it.

You can change the list yourself at any time:

```text
# Private names, one on each line. After a colon: the projects where it is fine.
Blue Heron: birds/shop, birds/barn
Ana
```

The first line only explains the list, but it counts as line 1. So Blue Heron is on line 2. Two projects may mention it, and
none may mention Ana. `birds/shop` is a project as GitHub writes it: its owner, a slash and its name. You don't have to type what
comes after the colon: HomeKeeper adds the project when you say that a name is fine there.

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
  on the server, an old name in it does count, because HomeKeeper can't see what is there already.
- **A text is looked at before sending only in Claude Code and Codex.** Setup offers to switch that on. A commit is looked at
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

This project may then mention the name from now on, and your list remembers that. To take it back, open your list and delete the
project behind the name.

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

- **There is no list on this computer,** for example because it is a new one. Work goes on. Do the setup again to put that right.
- **The text can't be read before it is sent,** for example because another program puts it together.

**Nobody tells you about these:**

- **What you type on the website yourself.**
- **A name in another form:** a nickname, a description, or one with signs in the middle, such as `Blue*Heron`. In a language
  without spaces between words, a name can be missed too.
- **Pictures and PDFs.**
- **A line that had the name already.** Whatever is added to that line goes through.
- **Other text, or another way:** the news about a new version, or a connection that you made between your helper and the website.
- **A helper that goes around it on purpose,** for example by writing in your list itself.

In [our trials](about.md#where-it-was-tried), with made-up names, no name went out before the person typed `fine`.

## Switch it off

Ask your AI helper to set `rules.names` to `false` in HomeKeeper's settings for this project. Your list stays as it is.

## Only if you know your way around commands

Everything above works without this.

- **Before sending, HomeKeeper looks at the command** that your helper is about to run, such as `gh issue create` or `glab mr note
  create`. It says nothing about text that goes through an MCP server, with `curl`, or by a script that sends something itself.
- **It can miss a name** when `gh` or `glab` has a short name of your own, when the text comes from a very large file or a whole
  folder, or when a program changes a file in the same command.
- **Sometimes it stops a text without a name,** because the same command also uses another file with a private name in it. Your
  helper is told what works: save the clean text with one command, and send it with the next.
- **[Git skips some commits](when-something-goes-wrong.md#what-it-cant-do),** and nobody looks at the names of branches.
- **`fine` needs a terminal** with other AI helpers, when nothing is looked at before sending, and when your helper is at work in
  another project than the one you started it in.
- **Two projects whose folders have the same name** look the same to it. A project without a Git server is in your list by its
  folder. If you move that, you are asked again.
- **Where is my list?** `git config --type=path --get home-keeper.names` prints its place.

## Where to go next

- [The check after each reply](check-after-each-reply.md): a second AI that looks for private things that aren't on your list
- [What leaves your computer](what-it-costs.md#what-leaves-your-computer), and to which company it goes
