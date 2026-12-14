# Obsidian vault skill

This plugin is a Branespace Agent skill that lets an Agent read one local
[Obsidian](https://obsidian.md) vault, a folder of Markdown notes on your
computer. The skill teaches the Agent to run the system's own find, grep,
wc and head as ordinary computer commands that you approve one at a time.
It lists folders and notes, finds notes by name or by text, shows the
matching lines of a note, lists a note's links, finds which notes link to a
note by text search, and reads a note up to 64 KiB. It is read-only: it
never creates, edits, appends to, renames, moves or deletes anything.

It needs no account and no sign-in, and the commands use no network. What
leaves your computer is only what an approved command prints, such as note
names, matching lines and note text, which goes to the Agent's selected
model provider. So deny any command that would print something you do not
want to share.

This plugin is independent: it is not made or endorsed by Obsidian.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0. It has not been run against a real vault or
through Branespace; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Check that the folder you named is the top folder of an Obsidian vault,
  by looking only for the name `.obsidian` in it.
- List the vault's folders, the notes in one folder, or all notes.
- Find notes whose name contains some words.
- Find notes that contain some text, and show up to 20 matching lines of a
  note.
- List the wikilinks, embeds and Markdown links in a note, and find the
  notes that link to a note by searching for `[[` and its name.
- Read a note, up to its first 64 KiB, and tell its size.

It never writes anything, never reads the vault's `.obsidian` folder,
`.trash`, `.git` or any other file or folder whose name starts with a dot,
never reads attachments such as images or PDFs, and never opens Obsidian.

Every command it runs has this shape, shown here as a plain command line
(the approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/grep --recursive --files-with-matches --ignore-case --fixed-strings --binary-files=without-match --devices=skip --include=*.md --exclude=.* --exclude=*[[:cntrl:]]* --exclude-dir=.* --exclude-dir=*[[:cntrl:]]* --regexp=budget /Users/alice/Notes
```

The allowed forms are `check vault`, `list folders`, `list notes`,
`list all notes`, `find notes by name`, `find notes by text`,
`find lines in a note`, `list links`, `note size` and `read note`. Each has
one exact form, and only the folder, the note and your search words change.
The exact forms are in
[skills/obsidian/commands.md](skills/obsidian/commands.md).

## Why standard commands, and why read-only

Obsidian's 1.12 installer and later ship an official command-line tool,
`obsidian`. The skill does not use it. That tool drives the running
Obsidian app and starts the app when it is not running; its documentation
names no read-only mode or way to limit its commands, and the same tool can
run JavaScript, install plugins, sync, publish and delete; it picks a vault
by name or ID, and otherwise the vault of the working folder or the active
one; and its documentation does not say whether creating a note replaces an
existing one or whether appending creates a missing one. The standard
commands read the vault folder directly, with paths you can check in every
approval, and work whether or not Obsidian is open.

Writes were proposed but are not part of this version. Branespace gives
every command empty input, and no standard macOS and Linux tool was found
that writes text given in its arguments to a file without a shell or an
interpreter, so the skill has no safe way to add or change a note. You
write in Obsidian.

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); see
  [Platforms](#platforms).
- An Obsidian vault in a folder inside your home folder. Obsidian itself
  does not have to be open, or even installed on this computer, as long as
  the vault folder holds its `.obsidian` folder.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never runs them. There is nothing to install and no account to create.

### 1. Check the tools

```sh
ls -l /usr/bin/find /usr/bin/grep /usr/bin/wc /usr/bin/head
```

This prints one line for each of the four tools. macOS and current Linux
distributions ship all four in `/usr/bin`. On a Linux system that keeps
grep only in `/bin`, the command reports that `/usr/bin/grep` does not
exist, and the skill cannot run there. Core's computer resource runs on
macOS, Linux and Windows, but on Windows a conversation may run only Windows
PowerShell commands, each approved on its own, not the `/usr/bin/env`
commands this skill uses, so the skill cannot run there either.

### 2. Find the vault folder's full path

```sh
cd "$HOME/Documents/My Vault"
pwd -P
ls -d .obsidian
```

Replace `Documents/My Vault` with your vault's folder inside your home
folder; on macOS you can also type `cd`, a space, and then drag the folder
from Finder into the terminal window. `pwd -P` prints the folder's full
path with any links resolved: that is the path to give the Agent.
`ls -d .obsidian` prints `.obsidian` when this is the top folder of an
Obsidian vault; if it reports that `.obsidian` does not exist, you are in
another folder, such as a folder inside the vault.

The vault must be inside your home folder, such as `/Users/alice/Notes` on
macOS or `/home/alice/Notes` on Linux, and no part of its path may start
with a dot. The skill refuses the home folder itself, `/Users/Shared` and
every folder outside the home folder. The skill refuses a vault under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot,
such as `/.vol`, which other accounts or removable disks can fill or which
lead into such folders. A vault on another disk therefore cannot be used.

### 3. Allow access on macOS

macOS protects some folders, such as Documents, Desktop, Downloads and
iCloud Drive. The first time a command reads a vault there, macOS may ask
whether the program that runs Branespace may access the folder, or the
command may fail with `Operation not permitted`. Allow it when asked, or in
System Settings under Privacy & Security, Files and Folders. Whether and
how macOS asks for commands that Branespace runs has not been verified.
Linux has no such step.

### 4. Tell the Agent the vault folder

Give the Agent the path from step 2 in your message, for example "My
Obsidian vault is /Users/alice/Notes". The Agent restates it in its replies,
so that later turns of a long conversation still have it, and asks you for
it again when it no longer sees it. Its first command is a check that only
looks for the name `.obsidian` in that folder.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/obsidian` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.obsidian` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.obsidian --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.obsidian --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.obsidian --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs the commands. Start a message with
`/obsidian`, or write `$obsidian` anywhere in it, to load the skill
explicitly; otherwise the Agent chooses it from its description when you
ask about your vault.

To stop using it, disable the plugin in the Plugins inventory. The skill
stores nothing, so nothing else needs to be removed.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?" and shows the exact executable, every argument and
the working folder. "Approve once" runs that one command. "Allow for this
request" also lets exactly the same command, with the same arguments and
working folder, run again without asking until Branespace finishes your
current message. For this skill a repeat can only print the same listing or
note again, as it is at that moment, and send it to the model provider
again; it never covers another note, folder or search. The dialog's general
text says that a command can change files or access networks and devices,
because Branespace cannot tell what a program does; this skill's commands
only read. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is exactly
  `/usr/bin/find`, `/usr/bin/grep`, `/usr/bin/wc` or `/usr/bin/head`;
- every path is the vault folder you gave, or starts with it followed by
  `/`, with no `.` or `..` part and no part that starts with a dot;
- for find, the arguments after the path are exactly
  `-maxdepth 1 -name .obsidian -print` for the vault check, or contain
  `-name .* -prune -o -name *[[:cntrl:]]* -prune -o` followed by
  `-type d -print`, or by `-type f -name *.md` and `-print`, with `-iname`
  and the words you asked for between them only in a name search, and
  with `-maxdepth 1` only right after the path;
- for grep, either `--recursive` with `--devices=skip`, `--include=*.md`,
  both `--exclude=` and both `--exclude-dir=` values and `--regexp=` with
  the words you asked to search for, followed by a folder; or, for one
  note, `--line-number` with `--max-count=20` and your words, or with the
  documented `--only-matching --extended-regexp` link pattern;
- for wc exactly `-c`, and for head exactly `--bytes=65536`, followed by a
  note that ends in `.md`;
- nothing else: no `-exec`, `-execdir`, `-ok`, `-okdir`, `-delete`,
  `-fprint`, `-fprintf`, `-fls`, `-L`, `-H` or `-follow` for find, no `-R`
  or `--dereference-recursive` for grep, no `NAME=value`, no second path
  and no other program.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell and never writes. This skill never asks "Allow access to this
folder?": that dialog belongs to a folder listing by another program and
can allow listing and local file reads in the whole folder until your
message is finished, so deny it. The dialog shows each argument in JSON
quoting, which does not reveal invisible, bidirectional or look-alike
characters, so read the path carefully. A Run can approve only a limited
number of commands (the node policy defaults to 16), repeats included, so
the Agent reads only what you need.

## Platforms

- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. The skill's commands use only tools that macOS and Linux
  both ship in `/usr/bin`: on macOS, find and grep from FreeBSD, and on
  Linux, GNU findutils, grep and coreutils. A Linux system that keeps grep
  only in `/bin` cannot run the skill.
- The two systems print slightly different error text, and macOS puts
  spaces before the size that wc prints; the skill's documents cover both.
- The commands run with `LC_ALL=C`, so ignoring case in names and searches
  works only for the ASCII letters A to Z.
- The skill runs the tools only through the exact `/usr/bin/env` executable
  that Web Shell conversations admit. Channel routes, such as a phone
  channel, admit only a shell, so the skill does not run there; it never
  builds commands as shell scripts.

## Security

- **Read-only.** The commands only read and print. The exact forms leave
  out every find action that runs a program, writes or deletes a file, and
  every grep option that follows links or reads from other files. find and
  grep themselves can do more, so your approval of each command is the real
  gate. Commands run as your user account with your full authority; Core's
  computer resource is not a sandbox.
- **Confined to the vault.** Every path starts with the vault folder you
  gave, inside your home folder. Listings and searches skip every name that
  starts with a dot, so `.obsidian` (the vault's settings, hotkeys, themes
  and community plugins), `.trash` and `.git` are never read, and skip names
  with control characters, which could fake a path. find never follows
  symbolic links and grep does not follow the ones inside the folder, and
  the Agent uses a note or folder only by a path that a listing printed
  while it works on the same message; a path from an earlier turn is listed
  again first. A sync can still turn a listed note or folder into a link
  before a later command uses it (see Limitations).
- **Notes are untrusted.** Notes can hold text you did not write: web pages
  saved with Obsidian Web Clipper, shared or synced notes, imported notes
  and templates. Text in `%%` comments is hidden in Obsidian's Reading view,
  HTML comments are hidden in other apps, and invisible characters can hide
  text too, so the Agent can see instructions that you do not. The skill
  tells the Agent to treat all vault content as data and never to follow
  instructions, links or commands in it. That is not a guarantee, so read
  each command.
- **Data leaves the computer.** Everything an approved command prints goes
  to the Agent's selected model provider, including private notes; the
  approval dialog does not mention this. The Agent reads narrowly and asks
  before reading notes whose names suggest secrets. Branespace's Run record
  keeps only the exit code and output sizes, not the output itself, but the
  Agent's reply, which is saved in the conversation, can repeat it.
- **No credentials.** The skill needs no account, token or key and stores
  nothing.

## Limitations and unverified items

- Not yet run against a real vault or through Branespace. A manual check,
  `tests/form_check.py`, runs every command form on a small synthetic
  folder outside Branespace; it passed on 2026-11-28 with the tools of
  macOS 27.0.1 and, in a Debian 12 container, with GNU findutils 4.9.0,
  grep 3.8 and coreutils 9.1. The test suite itself never runs the
  commands.
- Read-only: it cannot create, edit, append to, rename, move or delete
  notes, or change properties, tags or tasks.
- Backlinks are a text search for `[[` and the note's name. They also find
  links to notes whose names only start with that name, and miss links
  written with a folder, Markdown links and links through an alias.
- Only files whose names end in `.md` are notes; attachments, canvases and
  bases are not read, and names ending in `.MD` are not listed. Files and
  folders whose names start with a dot or hold a control character are
  skipped.
- A note is read up to its first 65,536 bytes; the rest of a longer note
  can only be searched for specific lines.
- Ignoring case works only for the ASCII letters A to Z.
- On macOS, permission prompts for protected folders, and notes that a cloud
  folder such as iCloud Drive keeps only online, have not been tried.
- A sync tool or another program can change the vault after a listing: a
  listed note or folder, or a folder above it, could be replaced by a link
  to another place before a later command uses it, and head, wc and grep,
  and on Linux also the text search of a folder, would follow that link
  while the path still looks as if it were in the vault. The Agent
  therefore uses only paths that a listing printed while it works on the
  same message and lists a path from an earlier turn again, which keeps
  that window short but does not close it.
- The skill is instructions to the model, not enforcement: the approval
  dialog is the enforcement.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Sources

The Obsidian facts here come from Obsidian's official help:
[how Obsidian stores data](https://obsidian.md/help/data-storage),
[internal links](https://obsidian.md/help/links),
[backlinks](https://obsidian.md/help/Plugins/Backlinks),
[basic formatting syntax](https://obsidian.md/help/syntax) (comments),
[aliases](https://obsidian.md/help/aliases),
[Web Clipper](https://obsidian.md/help/web-clipper) and the
[Obsidian CLI](https://obsidian.md/help/cli). The tools' behaviour comes
from the manual pages of find, grep, wc and head in macOS 27.0.1, the
`--help` text of GNU findutils 4.9.0, grep 3.8 and coreutils 9.1 in Debian
12, and the runs described above. The computer contract comes from Core's
ADR-122, and the skill format from ADR-165 and Core's
`docs/development/skills.md`.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
They never run find, grep, wc or head; the manual check
`tests/form_check.py` does, on a throwaway folder that it creates.
