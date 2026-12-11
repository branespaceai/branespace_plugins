# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails
with exit code 7 on the local route, or with HTTP 403 or exit code 26, walk
them through the relevant steps and let them do everything themselves. The
plugin's README has the same steps.

The skill has two routes, and the user sets up one or both:

- the local route reads the library from the Zotero desktop app on the same
  computer, through its local API at `http://127.0.0.1:23119/api/`, with no
  key (steps 1, 2, 7 and 8);
- the web route reads the library that the user syncs to zotero.org,
  through the Zotero Web API at `https://api.zotero.org/`, with an API key
  that the user creates (steps 1 and 3 to 8).

Setting and page names in Zotero come from Zotero's documentation and
source and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The skill's commands need curl 7.76.0 or newer, for `--fail-with-body`,
and the web route needs 7.83.0 or newer: only 7.83.0 stops with exit code
26 when the `-K` file is missing, and an older curl sends the request
without the key. curl 8.4.0 or newer stops oversized responses more
reliably; the skill was written against curl 8.7.1. macOS includes curl at
`/usr/bin/curl`. Linux distributions ship different versions: Ubuntu 22.04
ships curl 7.81.0, which serves the local route but is too old for the web
route. Core's computer resource runs on macOS, Linux and Windows, but on
Windows a conversation may run only Windows PowerShell commands, each
approved on its own, not the `/usr/bin/env` commands this skill uses, so the
skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that the path
finally leads to. Its owner, the third column, must be `root` or the user, and
only the owner may change it: the first column holds a `w` at most in the
owner's three letters, as in `-rwxr-xr-x` or `-r-xr-xr-x`. The skill tells the
Agent to refuse some shared folders in curl's path by their names only, so
this line is what shows that no other account can change the program that
reads the key file.

## 2. Turn on Zotero's local API

For the local route only. The local API arrived in Zotero 7.0 (August 9,
2024); Zotero 10.0.10 (December 4, 2026) is the latest release. In the
Zotero app, the user opens Settings (on macOS under the Zotero menu, on
Linux under Edit), then Advanced, and turns on "Allow other applications on
this computer to communicate with Zotero". It is off by default. Zotero
answers only while it is running.

Before turning it on, the user knows what it does:

- every program on the computer, the user's own and those of other
  accounts, can then read the whole library through the local API without
  any password: items, notes, tags, collections and where the attachment
  files are on disk. Zotero's documentation warns that local programs can
  read the library;
- in Zotero 10 a program can also ask for permission to change the library;
  Zotero then shows a dialog with "Allow", "Always Allow" and "Deny". No form
  of this skill asks for it, so the user chooses Deny for any such dialog that
  they did not start themselves, and can withdraw remembered permissions with
  "Clear Write Authorizations" in the same Advanced settings;
- Zotero listens on `127.0.0.1` only, so other computers cannot reach it,
  as long as the user does not forward the port;
- when Zotero is not running, any program on the computer can listen on port
  23119 in its place, and one that took the port before Zotero started keeps
  it while Zotero runs: it then sees what the skill asks for (search words,
  keys, style names) and can answer anything, which the skill tells the Agent
  to treat as untrusted text.

The user turns the setting off again when the skill is not in use. The
skill works only with port 23119, Zotero's default; if the user changed
`extensions.zotero.httpServer.port` in Zotero's advanced configuration, the
local route cannot be used. Then, with Zotero running, the user checks it:

```sh
curl -q --proto '=http' --proto-redir '=http' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 'http://127.0.0.1:23119/api/users/0/groups?v=3&format=json&limit=100'
```

This prints the user's group libraries as JSON, or `[]` when there are
none, and changes nothing. An error ending in `403` with
`Local API is not enabled` means that the setting is off; exit code 7,
`Failed to connect`, means that Zotero is not running. The quotes around
`=http` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup, and the quotes around the address
keep zsh from reading `?` as a file pattern.

## 3. Create a read-only API key

For the web route only. The Web API serves only what the Zotero app has
synced to zotero.org, so the user turns on syncing in the app first if they
want the web route. Signed in at zotero.org, the user opens the API keys
page, `https://www.zotero.org/settings/keys`, chooses to create a new
private key, and:

- names it, for example, `Branespace (read-only)`, a key for this use only,
  as Zotero's documentation asks of third-party services;
- under the personal library, keeps "Allow library access" on, and turns
  "Allow notes access" and "Allow write access" off;
- under "Default Group Permissions", chooses None, or Read Only if the
  Agent should read group libraries too, never Read/Write;
- saves the key, copies it and never pastes it into a conversation.

The same page shows the user's user ID for API calls, a number, which the
user notes for step 7; it is not the username. A key with write access
could change and delete everything in the library, and notes access would
let the Agent read the user's notes; this skill needs neither.

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

For the web route only. This prints only the names of proxy and certificate
variables that curl would use in this terminal. Branespace runs curl
without them, so the Agent's commands connect to Zotero directly and check
its certificate with curl's default certificate store. If a proxy name
prints and the network allows web traffic only through that proxy, or a
certificate name prints because the network inspects encrypted traffic, the
step 6 check can pass in this terminal while the Agent's commands fail (with
exit code 6, 7, 28 or 60; not verified), and the web route cannot be used on
that network. If nothing prints, nothing changes. `CURL_HOME` does not
matter: with `-q` first, curl reads no `.curlrc` file. Values of these
variables can contain passwords: the user never pastes them into a
conversation.

## 5. Save the key in a curl configuration file

```sh
(
set +x +a; unset ZOTERO_KEY ZOTERO_FILE
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-zotero
chmod 700 ~/.config/brane-zotero
umask 077
ZOTERO_KEY= ZOTERO_FILE=
while [ -z "$ZOTERO_KEY" ]; do
  printf 'Zotero API key (hidden), then Return: '
  read -rs ZOTERO_KEY || { ZOTERO_KEY=; break; }
  printf '\n'
  case "$ZOTERO_KEY" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*) ZOTERO_KEY= ;; esac
  [ ${#ZOTERO_KEY} -eq 24 ] || ZOTERO_KEY=
done
trap - TSTP
[ -n "$ZOTERO_KEY" ] && ZOTERO_FILE=zotero.curl
[ -n "$ZOTERO_FILE" ] && command rm -f ~/.config/brane-zotero/"$ZOTERO_FILE" && printf 'header = "Zotero-API-Key: %s"\n' "$ZOTERO_KEY" >| ~/.config/brane-zotero/"$ZOTERO_FILE" && chmod 600 ~/.config/brane-zotero/"$ZOTERO_FILE" || ZOTERO_FILE=
printf 'Zotero key file: %s\n' "${ZOTERO_FILE:-none; nothing was saved}"
)
```

For the web route only. The block is for bash or zsh: in ksh93, for one,
`read -s` does not hide the key: the terminal shows it, and it is saved to the
shell history, so in another shell the user starts bash or zsh first. The user
pastes the whole block and presses Return. When it asks for the key, with
`Zotero API key (hidden), then Return:`, the user pastes the key and presses
Return; nothing is shown while they do. The user never pastes the key before
the block asks for it. Control-Z does nothing at the prompt; Control-C cancels
the block, and nothing is saved. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so no
  line of the block is taken as the key. They also run the block in a
  subshell, so the key and `umask 077` end with the block, even if the user
  presses Control-C at the prompt;
- some shells, such as macOS's bash 3.2, run a pasted block at once, and
  others, such as zsh with bracketed paste, wait for Return. The `while` loop
  therefore asks for the key with a visible prompt and asks again after an
  empty line: the Return after the paste is never taken as the key, and the
  key is never pasted at the shell's own prompt, where the shell would show it
  and keep it in its history. Control-D ends the loop and drops what was
  pasted, so nothing is saved and an old key file stays as it was. When bash's
  `TMOUT`, which some servers set, ends the wait for the key, the loop ends
  the same way, and the block says that nothing was saved: the user pastes the
  block again before the key, which would otherwise go to the shell, shown and
  kept in its history. If bash's `TMOUT` ended the wait after the user had
  pasted the key but before pressing Return, the key is now on the shell's
  command line, shown: the user presses Control-C, not Return, to drop it
  (Control-U would keep it in the shell's kill ring, from which Control-Y
  brings it back), then pastes the block again;
- `set +x +a` keeps a shell that traces its commands from showing the key and
  one that exports every variable from handing it to `rm` and `chmod`, and
  `unset` drops any variable of the same names, for this block only;
  `umask 077` makes the files it creates readable only by the user;
- `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0` acts in the block only: it
  turns off job control in the block, makes Control-Z do nothing while the
  block waits (stopped there and resumed with `fg`, the block would keep
  waiting while the terminal showed what is pasted, the key included), drops a
  DEBUG trap that the block inherited, and turns off core files for the block
  and the commands it runs. Without it, in zsh with its `POSIX_JOBS` option
  set, the block would show its prompt and end at once, saving nothing,
  because `read` fails there; in bash 5.1 and 5.2 with a DEBUG trap and its
  `set -T` or `extdebug` option, that trap would hand the terminal back to the
  shell after the block's `mkdir` and `chmod`, and the block would show its
  prompt but stop in `read -rs`. Either way, a key pasted then would go to the
  shell, which would show it and keep it in its history. And where the user's
  shell has core files turned on, such as with `ulimit -c unlimited`,
  Control-\ while the block runs would end it and could leave a core file, in
  the current folder or wherever the system keeps them: a copy of the block's
  memory, the key included once it is read;
- `read -rs` reads the key without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` line and the length line in the loop take a key exactly 24
  characters long that holds only the ASCII letters and digits that the `case`
  line lists, and the loop asks again after other values, such as a `fg` typed
  at the prompt out of habit or the lines of the block pasted a second time,
  so none of them runs in the shell. A quote, a backslash or a space would
  break the file's quoted line. The letters are spelled out one by one because
  macOS's bash lets a range such as `A-Z` match accented letters too. Zotero's
  server makes every key from 24 ASCII letters and digits (its source code); a
  key of another form is asked for again. One exception, in the locales tried:
  in bash with its `nocasematch` option set and a UTF-8 locale, the `case`
  line also lets through the Kelvin sign and the capital I with a dot above,
  which bash takes for k and i. No Zotero key holds either, and neither breaks
  the file's line;
- `trap - TSTP`, right after the loop, gives Control-Z back once the key is
  read: it then stops the block, and `fg` resumes it. zsh runs `rm` and
  `chmod` with Control-Z at its default, so with Control-Z still ignored in
  the block, Control-Z would stop either of them and leave the block waiting
  for it until Control-C. Apart from that, in zsh 5.9 the block now and then
  does not come back after that `fg`, a fault in zsh itself: Control-C ends it
  then. By then the block has removed the key file it was replacing, if any,
  and may or may not have written the new one, so the user runs the block
  again;
- the line after it names `zotero.curl` only once a key was read, so nothing
  is written after Control-D;
- `ZOTERO_KEY= ZOTERO_FILE=`, before the loop, starts both names empty, so the
  lines after the loop also work in a shell with `set -u`, which stops at a
  name that was never set: without `ZOTERO_FILE=` there, a block that read no
  key would stop with an error before its last line, and the user's shell, if
  it also has `set -e`, would exit;
- `printf` is built into the shell (zsh and bash), so the key is in no
  program's command line;
- the file holds exactly one line, `header = "Zotero-API-Key: ..."`, the
  header that Zotero's documentation recommends, which curl reads with `-K`;
- `command rm -f` first removes an old key file, or a symbolic link in its
  place, so that the new file is a regular file that `umask 077` creates
  readable only by the user; `>|` writes it even when the shell's `noclobber`
  option is set; and if removing it, writing it or `chmod 600` fails,
  `ZOTERO_FILE=` clears the name. `command` runs the `rm` program itself, not
  an alias or function of the same name that the user's shell may have, such
  as one that moves files to a trash folder, which would keep the old key file
  there;
- the last `printf` names the file written, or says that nothing was saved.

The lines hold no `!`, which zsh, the default shell on macOS, reads as a
history reference in an interactive terminal. The key goes nowhere else:
not into an environment variable for Branespace, a URL, a command line, a
prompt or a conversation. To replace it later, the user runs the same lines
again.

## 6. Check it

```sh
ls -ld ~/.config ~/.config/brane-zotero ~/.config/brane-zotero/zotero.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-zotero/zotero.curl 'https://api.zotero.org/keys/current?v=3' | sed '/"key"/d'
```

For the web route only. The `ls -ld` line shows the folders and the file
themselves. None of the three lines may start with `l`, a symbolic link, or
the key file lives somewhere else than its path says; the second must show
`drwx------` and the third `-rw-------`, and all three the user's own name
as owner. A `~/.config` that is a link, for example into a folder of
dotfiles that is synced or published, would carry the key file there.

The curl line asks Zotero which key the file holds and changes nothing. It
prints the key's `userID`, the user's `username` and the key's `access`:
under `user`, `library` must be `true` and `write` and `notes` must not be,
and under `groups` nothing may show `write` as `true`. Zotero's reply also
holds the key itself, on a line of its own; `sed '/"key"/d'` drops every
line that contains `"key"`, so the key does not show on the screen, and if
Zotero ever sent the reply as one line, nothing at all would show. An error
ending in `403` means that the key is wrong or revoked, or that the file has
no header line: the user writes it again (step 5). The Agent never uses this
request: its reply holds the key. The file holds a live key, so it is never
pasted into a conversation.

## 7. Tell the Agent the routes and paths

The Agent uses only the routes, paths and user ID that the user names in a
message in this form, which they keep in their own notes and send at the
start of each conversation:

```text
Zotero setup
routes: local, web
curl: /usr/bin/curl
user ID: 1234567
config: /Users/alice/.config/brane-zotero/zotero.curl
```

- `routes` is `local`, `web` or `local, web`. For the local route alone, the
  message has only the `routes` and `curl` lines.
- `curl` is the output of `command -v curl`. The skill tells the Agent to take
  only a path of plain parts between single `/`, each of ASCII letters,
  digits, `.`, `_` and `-`, never `.` or `..`, the last of them `curl`, and to
  refuse a curl under `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`,
  `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`,
  `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable disks
  can fill or which lead into such folders.
- `user ID` is the number from step 3 or the `userID` from step 6.
- `config` is the full path of the key file, in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-zotero/zotero.curl` on macOS or
  `/home/NAME/.config/brane-zotero/zotero.curl` on Linux, so that the approval
  dialog shows the real file. The skill tells the Agent to accept no other
  place.

The message holds no key, only the routes, the paths and the user ID. The
Agent restates them in its replies, so that later turns of a long
conversation still have them, and asks for this message again when it no
longer sees them.

## 8. First live use

The first time, the user asks the Agent for small steps and compares each
with what Zotero shows:

1. the top-level collections of their own library, and the items of one
   collection;
2. a search for an item whose title they know, and that item's metadata;
3. a citation of that item in a style that Zotero lists in its Cite
   settings, compared with the same citation copied from the Zotero app.

The user tries one route at a time, and keeps the key out of any report.

## Replacing the key

A key stops working when the user deletes it on zotero.org, and Zotero then
answers HTTP 403. The user creates a new key (step 3) and runs the lines of
step 5 again; nothing else changes.

## Removing access

- Local route: in the Zotero app, under Settings, Advanced, the user turns
  off "Allow other applications on this computer to communicate with
  Zotero".
- Web route: on `https://www.zotero.org/settings/keys` the user deletes the
  key, and then deletes the key file:

  ```sh
  rm -f ~/.config/brane-zotero/zotero.curl
  ```
