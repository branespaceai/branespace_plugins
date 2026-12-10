# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or 403 or exit code 26, walk them through the relevant steps and let
them do everything themselves. The plugin's README has the same steps.

The skill uses the monday.com API at `https://api.monday.com/v2` with the
user's personal API token only: app tokens and OAuth tokens are not
supported. Menu names in monday.com come from monday.com's documentation and
may differ.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, and
from 7.83.0 on curl stops with exit code 26 when the `-K` file cannot be
opened, where curl 7.82.0 carries on and sends the request without the
token, with no warning under the skill's `-sS`. curl 8.4.0 or newer stops
oversized responses more reliably; the skill was written against curl 8.7.1.
macOS includes curl at `/usr/bin/curl`. Linux distributions ship different
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill has
no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

## 2. Get the personal API token

In monday.com, the user opens the menu under their profile picture, chooses
Developers, then API token (some pages call it My access tokens), and
chooses Show. An account admin can also find it under Administration,
Connections, Personal API token. Admins and members can use a personal API
token; viewers, guests and deactivated users cannot, and an admin can
restrict who may generate tokens under Administration, Permissions (from
monday.com's support pages; not verified).

The token has all permission scopes and acts as the user: it can do
everything the user can do in monday.com, on every board the user can see,
including deleting boards and items, and it cannot be limited to reading or
to some boards. monday.com documents no expiry; the token works until the
user regenerates it. monday.com offers no narrower token for one person:
legacy app tokens stopped working on 2026-10-01, and the newer OAuth tokens
expire, so neither can live in a curl configuration file. The skill's fixed
documents and the user's approval of every command are the only limits.

The user copies the token for step 4 and never pastes it into a
conversation. For the first changes, the user picks a disposable classic
board without consequential automations, because changes, new items and
updates can start automations and notify people.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.monday.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 5
check can pass in this terminal while the Agent's commands fail (with exit
code 6, 7, 28 or 60; not verified), and the skill cannot be used on that
network. If nothing prints, nothing changes. `CURL_HOME` does not matter:
with `-q` first, curl reads no `.curlrc` file. Values of these variables can
contain passwords: the user never pastes them into a conversation.

## 4. Save the token in a curl configuration file

```sh
(
set +x +a; unset MD_TOKEN
set +m; trap '' TSTP; trap - DEBUG
mkdir -p -m 700 ~/.config/brane-monday
chmod 700 ~/.config/brane-monday
umask 077
MD_TOKEN=; while [ -z "$MD_TOKEN" ]; do printf 'monday.com API token (hidden), then Return: '; read -rs MD_TOKEN || break; printf '\n'; done
case "$MD_TOKEN" in ''|*[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) printf 'Unexpected characters: nothing was saved.\n' ;; *) rm -f ~/.config/brane-monday/monday.curl && printf 'header = "Authorization: %s"\n' "$MD_TOKEN" >| ~/.config/brane-monday/monday.curl && chmod 600 ~/.config/brane-monday/monday.curl ;; esac
)
```

The user pastes the whole block and presses Return. When it asks for the
token, the user pastes the token and presses Return; nothing is shown. The
user never pastes the token before the block asks for it. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the token even in a shell that runs pasted lines one at
  a time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the token, and the token pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also make
  the block a subshell, so the token and `umask 077` end with it, even when
  Control-C stops it;
- in the first line, `set +x +a` keeps a shell that traces its commands from
  showing the token and one that exports every variable from handing it to
  `rm` and `chmod`, and `unset` drops any variable of the same name, for this
  block only;
- the second line, `set +m; trap '' TSTP; trap - DEBUG`, turns off job control
  in the block and makes it ignore Control-Z: stopped at the prompt and
  resumed with `fg`, it would show the token as it is pasted (with job control
  on, as zsh leaves it in the block when its `POSIX_JOBS` option is set, zsh
  would refuse that trap and end the block before it asks); `trap - DEBUG`
  drops a DEBUG trap that the block would inherit from a bash with `functrace`
  or `extdebug` (bash-preexec can set them), which in bash 5.1 and 5.2 gives
  the terminal back to the user's shell after `mkdir` and `chmod`, so the
  block would still ask but stop in `read -rs`, and the token pasted would go
  to the user's shell;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm;
- `umask 077` makes the file that the block writes readable only by the user;
- `read -rs` reads the token without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` line writes the file only when the token holds nothing but
  letters, digits, `.`, `_` and `-`, because a quote, a backslash or a space
  would break the header line; the letters are ASCII and listed one by one,
  because a range such as `A-Z` can match accented letters in some shells and
  locales; otherwise it prints a message and saves nothing (when replacing a
  token, the old file stays as it was), and the user copies the token again
  (that every monday.com token passes this check is not verified);
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: ..."` with the
  token and no `Bearer`, as monday.com's documentation shows it, which curl
  reads with `-K`, and no `API-Version` line, because the Agent's commands
  send the version themselves;
- `rm -f` first removes an old file, or a symbolic link in its place (such as
  one into a synced folder of dotfiles), so the token is never written through
  that link; `>|` writes the new file even when the shell's `noclobber` option
  is set, and `chmod 600` keeps it readable only by the user. If removing or
  writing the file fails, an error message shows why, and no token is saved.

The token goes nowhere else: not into an environment variable for
Branespace (such as `MONDAY_API_TOKEN`), a URL, a command line, a prompt or
a conversation. To replace the token later, the user runs the same lines
again.

## 5. Check it

```sh
ls -ld ~/.config/brane-monday ~/.config/brane-monday/monday.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-monday/monday.curl -H 'API-Version: 2026-07' --json '{"query":"query BraneCheck { me { id name account { id name } } version { kind value } }","variables":{}}' https://api.monday.com/v2
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
is the skill's CHECK and prints only the user's identity and the API
version, never the token: a JSON object with `data.me` holding the user's
`id`, `name` and `account`, and `data.version` with `"value":"2026-07"`. An
error ending in `401` means that the token is wrong or the file has no token
line: the user writes it again (step 4). An `errors` list in the reply means
that monday.com refused the request: the user reads its `message`. The
quotes around `=https` are needed because zsh, the default shell on macOS,
reads a word that starts with `=` as a command lookup, and the quotes around
`API-Version: 2026-07` keep it one argument. The file holds a live token, so
it is never pasted into a conversation.

## 6. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
monday.com setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-monday/monday.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-monday/monday.curl` on macOS, or
  `/home/NAME/.config/brane-monday/monday.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them,
and asks for this message again when it no longer sees them.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with what monday.com shows:

1. a CHECK, which must name the user and the account and show version
   2026-07;
2. a list of the boards;
3. a read of one board, with its groups and columns;
4. a list of that board's items;
5. a read of one item, its updates and the names of its files;
6. on a disposable classic board, a change of one text column of a test
   item, after checking the review and the approval dialog, and a read that
   confirms it;
7. separately, a new test item in a group of that board, and a read that
   confirms it;
8. separately, a plain-text update of two lines on that test item, and a
   read that confirms it and shows how monday.com keeps the line break.

The user never uses an important board for a test, and keeps the token out
of any report.

## Replacing the token

If the token may have leaked, or to rotate it, the user regenerates it in
monday.com where step 2 shows it, which ends the old token at once and also
breaks every other integration that uses it, and runs the step 4 lines again
with the new token. Where exactly the regenerate button is shown is not
verified.

## Removing access

- To end the Agent's access, the user regenerates the token as above: the
  old token stops working at once. Deleting the key file alone does not end
  the token.
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-monday/monday.curl
  ```
