# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with exit code 3 or 4, walk them through the
relevant steps and let them run the commands themselves. The plugin's README
has the same steps in more detail.

## 1. Create a personal access token

In Figma's file browser, the user opens the account menu at the top left,
chooses Settings and then the Security tab, and under Personal access tokens
chooses Generate new token. One token per integration: name it "Branespace".
Set the shortest practical expiry (Figma allows at most 90 days) and only
these scopes:

| Scope | Needed by |
| --- | --- |
| `current_user:read` | `whoami` |
| `file_metadata:read` | `meta` and `render` |
| `file_content:read` | `tree`, `node` and `render` |
| `file_versions:read` | `versions` |
| `file_comments:read` | `comments` |

Never choose `files:read`, which Figma deprecated because it reaches far
more, and no write scope. For metadata only, choose just `current_user:read`
and `file_metadata:read`: then `whoami` and `meta` work and Figma refuses the
other commands (exit code 4). Every personal access token reaches every file
the account can open; Figma cannot limit it to some files.

Figma shows the token once. The user copies it for the next step and never
pastes it into a conversation.

## 2. Save the token file

```sh
mkdir -p ~/.config/branespace-figma && chmod 700 ~/.config/branespace-figma
(umask 077; IFS= read -rs FIGMA_PAT && printf '%s\n' "$FIGMA_PAT" > ~/.config/branespace-figma/read-token)
```

These two lines need zsh, the default shell on macOS, or bash. After the
second line, the user pastes the token and presses Return. Nothing is shown,
the token stays out of the shell history and the variable exists only in that
subshell. If the second line prints an error or the prompt comes back at once,
the user does not paste the token: in another shell, such as tcsh or dash, it
would land at the prompt. They start `zsh` or `bash` and run both lines again.
The file is plain text: any program running as the user, and any backup of
the home folder, can read it.

The script refuses the file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the file 600 or 400. It also refuses a file
that does not hold exactly one token on one line, or is larger than 8 KiB. A
folder or file created earlier with other permissions keeps them;
`chmod 700 ~/.config/branespace-figma` and
`chmod 600 ~/.config/branespace-figma/read-token` fix that. To replace the
token later, the user runs the second line again.

## 3. Choose the interpreter

The script needs Python 3.9 or later, run by its absolute path:

- macOS: `/usr/bin/python3` runs the Python 3.9 of Xcode or the Command Line
  Tools. If neither is installed, it is expected to open an install dialog
  the first time (not verified here), so run `/usr/bin/python3 --version`
  once in the terminal first. A python.org or Homebrew Python 3.9 or later
  works too. After python.org's macOS installer, the user also runs its
  Install Certificates step (`Install Certificates.command` in the Python
  folder in Applications); without it, `check` shows `ca_certificates` 0 and
  every command that contacts Figma, such as `whoami`, fails the encrypted
  connection with exit code 8.
- Linux: often `/usr/bin/python3`, but some systems, such as Python
  container images, have only `/usr/local/bin/python3`. Check with
  `--version` that it is 3.9 or later.

The user tells the Agent the interpreter's absolute path. The skill never
looks it up. The Agent restates it in its replies, so that later turns of a
long conversation still have it, and asks for it again when it no longer
sees it.

The skill refuses an interpreter under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

## 4. Check it

These lines run the script from the plugin folder with the same sealed
environment Branespace uses. Replace `/usr/bin/python3` with the chosen
interpreter and `/path/to/skill.figma` with the plugin's folder:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.figma/skills/figma/figma_rest.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.figma/skills/figma/figma_rest.py whoami
```

`check` contacts nobody. It should end with exit code 0, show
`"token":"ok"`, and show `"turn_folder":false`, because a terminal is not a
Branespace turn folder. `whoami` contacts Figma once and prints the account's
id and handle, which proves the token and the encrypted connection.

## 5. Rotate the token

A token expires after at most 90 days, and Figma then answers 403 (exit code
4). Before that, the user creates a new token (step 1), saves it (step 2) and
revokes the old one in Figma's Security tab, which also shows when each token
was last used.

## Removing access

- Revoke the token in Figma: Settings, Security, Personal access tokens.
  Revocation takes effect immediately.
- Delete the file with `rm ~/.config/branespace-figma/read-token`.
