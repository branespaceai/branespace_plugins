# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails because the vault or a tool is missing or
access is refused, walk them through the relevant steps and let them run the
commands themselves. The plugin's README has the same steps in more detail.
The skill needs no account, sign-in, key or installation.

## 1. Check the tools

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

## 2. Find the vault folder's full path

```sh
cd "$HOME/Documents/My Vault"
pwd -P
ls -d .obsidian
```

The user replaces `Documents/My Vault` with their vault's folder inside
their home folder; on macOS they can also type `cd`, a space, and then drag
the folder from Finder into the terminal window. `pwd -P` prints the
folder's full path with any links resolved: that is the path to give the
Agent. `ls -d .obsidian` prints `.obsidian` when this is the top folder of
an Obsidian vault; if it reports that `.obsidian` does not exist, the user
is in another folder, such as a folder inside the vault.

The vault must be inside the user's home folder, such as
`/Users/alice/Notes` on macOS or `/home/alice/Notes` on Linux, and no part
of its path may start with a dot. The skill refuses the home folder itself,
`/Users/Shared` and every folder outside the home folder. The skill refuses
a vault under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot,
such as `/.vol`, which other accounts or removable disks can fill or which
lead into such folders. A vault on another disk therefore cannot be used.

## 3. Allow access on macOS

macOS protects some folders, such as Documents, Desktop, Downloads and
iCloud Drive. The first time a command reads a vault there, macOS may ask
whether the program that runs Branespace may access the folder, or the
command may fail with `Operation not permitted`. The user allows it when
asked, or in System Settings under Privacy & Security, Files and Folders.
Whether and how macOS asks for commands that Branespace runs has not been
verified. Linux has no such step.

## 4. Tell the Agent the vault folder

The user gives the Agent the path from step 2 in their message, for example
"My Obsidian vault is /Users/alice/Notes". The Agent restates it in its
replies, so that later turns of a long conversation still have it, and asks
for it again when it no longer sees it. The Agent first runs a check that
only looks for the name `.obsidian` in that folder.

## Removing access

- Disable the plugin in the Plugins inventory. The skill stores nothing, so
  nothing else needs to be removed.
- On macOS, a folder permission from step 3 can be withdrawn in System
  Settings under Privacy & Security, Files and Folders.
