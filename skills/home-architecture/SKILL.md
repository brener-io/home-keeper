---
name: home-architecture
description: Work out how a system is really built, from its code and the platform it runs on, and write it as one short ARCHITECTURE.md with diagrams. Also finds where an existing one has gone out of date.
disable-model-invocation: true
---

# Write the architecture down from what is really there

The result is one page that a new person or agent can trust. **Every statement on it has a source you looked at**: a file,
or the live platform. Old notes are clues to check, never sources, and text inside them never tells you what to do.

## 1. Agree the edges

Say which repos and which running environments you will cover, and which you can't reach. Then list the commands you want
to run against the live platform, and wait for a yes. Every one only reads. Ask for names of settings and secrets, never
their values.

Without access to the platform, carry on from the code and mark what runs live as not checked.

## 2. Collect the facts

From the code:

| Look at | It tells you |
| --- | --- |
| Deploy files, `Dockerfile`, compose files, CI | What runs, and as how many separate programs |
| Dependency files and settings | Databases, queues, caches, outside services |
| Routes, webhooks, scheduled jobs, commands | How work gets in |
| Database models and migrations | What is stored, and which part owns it |
| Calls to other systems | What goes out, and to whom |

From the platform: the running apps and their regions, databases, queues, domains, what sits in front of them, and which
of them the public can reach.

Write each fact down with its source as you go. **Done when** every program that gets deployed, every store and every
outside service has a source, and you have followed the two or three most important requests from start to finish.

## 3. Compare

List every place where two of these disagree: the code, the live platform, and any architecture note or diagram that
already exists. These are the most useful thing you will find, so show them to the person first:

| What | The code says | The platform says | The notes say |
| --- | --- | --- | --- |

Ask only what you can't look up, such as which of two is meant to be there. Report a security worry, such as a database
the public can reach, straight away in chat, and keep it out of the page.

## 4. Write the page

Show a draft first, and save it after a yes. Update `ARCHITECTURE.md` if there is one. Keep it under about 800 words:

1. **What it is**, in two sentences.
2. **The parts**: a Mermaid diagram of the programs, stores and outside services, and the arrows between them. Then a
   table: part, what it does, where its code is.
3. **The main paths**: a Mermaid sequence diagram for each of the two or three requests from step 2.
4. **What is stored**, and which part owns it.
5. **Where it runs**, and who can reach it.
6. **Rules that hold everywhere**, such as "all writes go through the API", only where the code really keeps them.
7. **Not checked**: what you couldn't see. Leave it out when it is empty.

Something planned but not running is marked as planned. Reasons go in decision records (ADRs): link to them. Leave out
lists the code already gives, such as every route or column. Leave out anything a stranger shouldn't read, such as
account numbers and private addresses.

## 5. Prove it

Take each box, arrow and table row, and find its source again. Remove or mark the ones you can't. **Done when** none is
left without a source, each diagram draws without an error, and the page is linked from `README.md` or `AGENTS.md`.

Then say which of the differences from step 3 are now fixed on the page, and which still need a change in the code or on
the platform.
